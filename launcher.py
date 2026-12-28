"""One local process for one provider. No credentials in arguments."""
import argparse
import os
import sys

def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--provider', choices=['vapi','openrouter'])
    parser.add_argument('--budget', help='monthly USD per Vapi assistant or OpenRouter key. Omit for hourly Vapi trends or the OpenRouter monthly cap')
    parser.add_argument('--minutes',help='Vapi only. Watch monthly minutes per assistant instead of cost')
    parser.add_argument('--email', help='optional recipient via local sendmail')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--demo',action='store_true',help='offline example only')
    mode.add_argument('--once',action='store_true',help='check live totals once instead of monitoring continuously')
    args=parser.parse_args()
    if args.minutes is not None and (args.provider=='openrouter' or args.budget is not None):
        parser.error('Use --minutes with Vapi only, without --budget.')
    provider='vapi' if args.minutes is not None else args.provider
    if args.demo:
        if args.email or args.budget:
            parser.error('Demo uses fictional amounts and cannot send mail.')
        provider=provider or 'openrouter'
    elif not provider:
        configured=[p for p,key in [('vapi','VAPI_PRIVATE_KEY'),('openrouter','OPENROUTER_API_KEY')] if os.getenv(key)]
        if len(configured)!=1:
            parser.error('Configure one supported key in the server environment, or select --provider if both exist. Try --demo offline.')
        provider=configured[0]
    if provider=='vapi':
        import voice_watch as runner
    else:
        import watch as runner
    sys.argv=[sys.argv[0]]
    if args.demo:
        sys.argv.append('--demo')
    elif not args.once:
        sys.argv.append('--watch')
    for key in ('budget','email','minutes'):
        if getattr(args,key) is not None:
            sys.argv.append('--'+key+'='+getattr(args,key))
    return runner.main()

if __name__=='__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
