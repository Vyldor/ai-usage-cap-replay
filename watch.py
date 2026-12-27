"""Read OpenRouter key usage locally. Never create or change a provider limit."""
import argparse
import calendar
import datetime as dt
from decimal import Decimal
from email.message import EmailMessage
import http.client
import json
import os
import re
import subprocess
import sys
import time

D = Decimal
UTC = dt.timezone.utc


def read_key(token):
    if not token or not re.fullmatch(r'[A-Za-z0-9._-]{8,512}', token):
        raise ValueError
    conn = http.client.HTTPSConnection('openrouter.ai', timeout=12)
    try:
        conn.request('GET', '/api/v1/key', headers={'Authorization': 'Bearer '+token,
                                                  'Accept': 'application/json'})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError
        raw = response.read(262145)
        if len(raw) > 262144:
            raise ValueError
        return json.loads(raw, parse_float=D)['data']
    finally:
        conn.close()


def value(x):
    if type(x) not in (int, D) or not D(x).is_finite() or not 0 <= x <= 10**12:
        raise ValueError
    return D(x)


def dollars(x):
    return f"${x:,.2f}"


def analyze(data, budget, now):
    if data.get('is_management_key') or data.get('is_provisioning_key'):
        raise ValueError
    paid = value(data['usage_monthly'])
    external = value(data['byok_usage_monthly'])
    provider_limit = budget is None
    if provider_limit:
        if data.get('limit_reset') != 'monthly' or type(data.get('include_byok_in_limit')) is not bool:
            raise ValueError
        budget = value(data['limit'])
        if budget <= 0:
            raise ValueError
    include_external = not provider_limit or data['include_byok_in_limit']
    total = paid + (external if include_external else 0)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    seconds = (now-start).total_seconds()
    duration = calendar.monthrange(now.year, now.month)[1]*86400
    estimated = total*duration/D(str(seconds)) if seconds >= 86400 else None
    status = ('LIMIT' if total >= budget else 'NEAR' if total >= budget*D('.8')
              else 'PACE' if estimated is not None and estimated >= budget else 'OK')
    lines = [f'{now:%Y-%m} UTC | {status} | One OpenRouter key',
             f'Credits {dollars(paid)}. Estimated external usage {dollars(external)}.',
             f'{"Provider monthly cap" if provider_limit else "Local monthly budget"}: {dollars(total)} of {dollars(budget)} used.']
    if not include_external:
        lines.append('This provider cap excludes external usage.')
    if total >= budget:
        lines.append('Budget reached. Check the largest jobs and retries before allowing more spend.')
    else:
        left = budget-total
        days = (D(duration)-D(str(seconds)))/86400
        per_day = (left/days).quantize(D('.01'), rounding='ROUND_DOWN')
        lines.append(f'{dollars(left)} left. Average at most {dollars(per_day)} per day for the rest of the UTC month.')
    if estimated is not None:
        lines.append(f'At this pace: {dollars(estimated)} for the month. Assumes steady usage.')
    if external:
        lines.append('External provider charges are estimates. Check the provider invoice.')
    lines.append('Monitoring only. No charges or access changed.')
    return status, '\n'.join(lines)


def deliver(recipient, subject, body):
    if recipient:
        msg = EmailMessage()
        msg['To'] = recipient
        msg['Subject'] = 'Vyldor | '+subject
        msg.set_content(body)
        subprocess.run(['/usr/sbin/sendmail','-i','-t'],input=msg.as_bytes(),
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                       check=True,timeout=20,env={'PATH':'/usr/bin:/bin'})
    print(body,flush=True)


def poll(token,budget,now,previous,recipient,fetch=read_key,send=deliver):
    try:
        status,body = analyze(fetch(token),budget,now)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,ArithmeticError,
            http.client.HTTPException, RecursionError):
        status,body='UNAVAILABLE','Check the standard OpenRouter key and connection. Spend is unknown.'
        if budget is None:
            body+=' Auto mode requires a positive monthly key cap. Otherwise set --budget in USD.'
    current=(now.strftime('%Y-%m'),status)
    if current!=previous:
        send(recipient,status,body)
    return current


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--budget',help='Monthly USD for the monitored key. Defaults to its monthly provider cap.')
    parser.add_argument('--demo',action='store_true')
    parser.add_argument('--watch',action='store_true',help='Check every 15 minutes until stopped')
    parser.add_argument('--email',help='Optional alert mailbox via local sendmail')
    args=parser.parse_args()
    if args.demo:
        if args.watch or args.email:
            parser.error('Demo is offline and one-shot only.')
        print('SIMULATION | Fictional usage')
        print(analyze(dict(usage_monthly=D('37.50'),byok_usage_monthly=0),D(100),dt.datetime(2026,11,10,tzinfo=UTC))[1])
        return 0
    if args.budget is not None and (not re.fullmatch(r'[0-9]{1,9}(?:\.[0-9]{1,2})?',args.budget) or D(args.budget)<=0):
        parser.error('Set a positive --budget in USD, e.g. --budget 100')
    if args.email and not re.fullmatch(r'[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',args.email):
        parser.error('Expected one mailbox')
    token=os.environ.get('OPENROUTER_API_KEY')
    if not token:
        parser.error('Run in an environment with OPENROUTER_API_KEY already configured.')
    previous=None
    while True:
        try:
            previous=poll(token,D(args.budget) if args.budget else None,dt.datetime.now(UTC),previous,args.email)
        except (OSError,subprocess.SubprocessError):
            print('Alert delivery failed. Check local mail configuration.',file=sys.stderr,flush=True)
            if not args.watch:
                return 3
        if not args.watch:
            return 2 if previous[1]=='UNAVAILABLE' else 0
        time.sleep(900)


if __name__=='__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
