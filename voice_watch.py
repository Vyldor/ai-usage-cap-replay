"""Check Vapi's current UTC month using only grouped cost and call counts."""
import argparse
import datetime as dt
from decimal import Decimal as D
import http.client
import json
import os
import re
import subprocess
import sys
import time

from watch import UTC, analyze, deliver, value


def request_body(now,start=None,minutes=False):
    start = start or now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    interval = dict(start=start.isoformat().replace('+00:00','Z'),
                    end=now.isoformat().replace('+00:00','Z'), timezone='UTC')
    field='minutesUsed' if minutes else 'cost'
    ops = [dict(operation='sum',column=field,alias='spend'),
           dict(operation='count',column='id',alias='calls'),
           dict(operation='count',column=field,alias='priced')]
    base = dict(table='call',operations=ops,timeRange=interval)
    return dict(queries=[dict(base,name='allCalls'),
                         dict(base,name='byAssistant',groupBy=['assistantId'])])


def fetch(token,now,start=None,minutes=False):
    if not token or not re.fullmatch(r'[A-Za-z0-9._-]{8,512}',token):
        raise ValueError
    conn=http.client.HTTPSConnection('api.vapi.ai',timeout=18)
    try:
        conn.request('POST','/analytics',body=json.dumps(request_body(now,start,minutes)),
                     headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
        r=conn.getresponse()
        if r.status!=200:
            raise ValueError
        raw=r.read(4194305)
        if len(raw)>4194304:
            raise ValueError
        return json.loads(raw,parse_float=D)
    finally:
        conn.close()


def metric(x):
    if isinstance(x,str) and re.fullmatch(r'[0-9]{1,13}(?:\.[0-9]{1,16})?',x):
        x=D(x)
    return value(x)


def read(row):
    n=metric(row['calls'])
    if n!=int(n) or metric(row['priced'])!=n:
        raise ValueError
    dollars=metric(row['spend'])
    if not n and dollars:
        raise ValueError
    return n,dollars


def validate(payload):
    if not isinstance(payload,list) or len(payload)!=2:
        raise ValueError
    entries={block['name']:block['result'] for block in payload}
    control,groups=entries['allCalls'],entries['byAssistant']
    if not isinstance(control,list) or len(control)!=1 or not isinstance(groups,list):
        raise ValueError
    n,total=read(control[0])
    records={}
    for row in groups:
        key=row['assistantId']
        if not isinstance(key,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,128}',key) or key in records:
            raise ValueError
        records[key]=read(row)
    if sum(c for c,_ in records.values())!=n or abs(sum(x for _,x in records.values())-total)>D('0.000001'):
        raise ValueError
    return records,total


def summarize(payload,now,budget):
    records,total=validate(payload)
    lines=[f'Vapi | {now:%Y-%m} UTC | {len(records)} active assistants | ${total:,.2f} reported call cost']
    events=[]
    for key,(n,cost) in sorted(records.items(),key=lambda i:-i[1][1]):
        status,body=analyze(dict(usage_monthly=cost,byok_usage_monthly=0),budget,now)
        if status!='OK':
            events.append((key,status))
            lines.append(f'{key}: {status}, {int(n)} calls, ${cost:,.2f} of ${budget:,.2f}.')
            lines.extend(body.splitlines()[3:-1])
    if not events:
        lines.append('No active assistant triggered an alert.')
    lines.append('One budget per assistant. No attribution to individual customers. External costs may be missing.')
    return (now.strftime('%Y-%m'),tuple(sorted(events))), '\n'.join(lines)


def minute_report(payload,now,limit):
    records,total=validate(payload)
    lines=[f'Vapi | {now:%Y-%m} UTC | {total:,.2f} minutes reported across {len(records)} assistants']
    events=[]
    for key,(n,used) in sorted(records.items(),key=lambda i:-i[1][1]):
        state='LIMIT' if used>=limit else 'NEAR' if used>=limit*D('.8') else 'OK'
        if state!='OK':
            events.append((key,state))
        lines.append(f'{key}: {state} | {int(n)} calls | {used:,.2f} minutes | '
                     f'{abs(limit-used):,.2f} minutes {"over" if used>limit else "left"}')
    lines.append('Per assistant. Vapi minutes may differ from separately billed carrier minutes. No calls blocked.')
    return ('minutes '+now.strftime('%Y-%m'),tuple(sorted(events))), '\n'.join(lines)


def example():
    return [dict(name='allCalls',result=[dict(calls=100,priced=100,spend=55)]),
            dict(name='byAssistant',result=[
                dict(assistantId='demo-a',calls=80,priced=80,spend=50),
                dict(assistantId='demo-b',calls=20,priced=20,spend=5)])]


def notify(state,body,email):
    if not email:
        print(body,flush=True)
        return
    summary=body.splitlines()[0]
    if state[0]!='UNAVAILABLE':
        summary+=f'\n{len(state[1])} assistants triggered an alert. See private server logs for IDs.'
    deliver(email,'Vapi '+('unavailable' if state[0]=='UNAVAILABLE' else 'minute check' if state[0].startswith('minutes ') else 'spend change' if state[0]=='trend' else 'budget check'),summary)
    if body!=summary:
        print(body,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo',action='store_true')
    parser.add_argument('--watch',action='store_true')
    parser.add_argument('--minutes',help='Monthly Vapi minutes per assistant instead of USD')
    parser.add_argument('--budget',help='Monthly Vapi call cost budget per assistant in USD. Omit for hourly trend checks.')
    parser.add_argument('--email',help='Optional alerts through local sendmail')
    args=parser.parse_args()
    if args.minutes is not None and (args.budget is not None or not re.fullmatch(r'[1-9][0-9]{0,8}',args.minutes)):
        parser.error('Choose a positive whole number of minutes instead of --budget.')
    if args.email and not re.fullmatch(r'[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',args.email):
        parser.error('Expected one mailbox')
    if args.demo:
        if args.watch or args.email:
            parser.error('Demo works offline only.')
        print('SIMULATION | Fictional usage')
        if args.minutes:
            print(minute_report(example(),dt.datetime(2026,11,21,tzinfo=UTC),D(args.minutes))[1])
            return 0
        from trends import compare
        print(compare(example(),example(),dt.datetime(2026,11,21,tzinfo=UTC))[1])
        return 0
    if args.budget is not None and (not re.fullmatch(r'[0-9]{1,9}(?:\.[0-9]{1,2})?',args.budget or '') or D(args.budget)<=0):
        parser.error('Set a positive --budget per assistant in USD.')
    key=os.environ.get('VAPI_PRIVATE_KEY')
    if not key:
        parser.error('Configure VAPI_PRIVATE_KEY in your server environment.')
    previous=None
    while True:
        now=dt.datetime.now(UTC)
        try:
            if args.minutes:
                state,body=minute_report(fetch(key,now,minutes=True),now,D(args.minutes))
            elif args.budget is None:
                from trends import check
                state,body=check(key,now)
            else:
                state,body=summarize(fetch(key,now),now,D(args.budget))
        except (OSError,ValueError,TypeError,KeyError,AttributeError,ArithmeticError,
                http.client.HTTPException,RecursionError):
            state=('UNAVAILABLE',())
            body='Vapi minutes unavailable or incomplete. Usage unknown.' if args.minutes else 'Vapi check unavailable or totals incomplete. Verify credentials and grouped call costs. Spend unknown.'
        if state!=previous:
            try:
                notify(state,body,args.email)
                previous=state
            except (OSError,subprocess.SubprocessError):
                print(body,flush=True)
                print('Mail delivery failed. Check sendmail.',file=sys.stderr)
                if not args.watch:
                    return 3
        if not args.watch:
            return 2 if state[0]=='UNAVAILABLE' else 0
        time.sleep(3600 if not args.minutes and args.budget is None else 900)


if __name__=='__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
