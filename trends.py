"""Explain recent Vapi spending changes without a manual budget."""
import datetime as dt
from decimal import Decimal as D
from voice_watch import fetch, validate


def compare(recent, history, end):
    latest,total=validate(recent)
    previous,_=validate(history)
    alerts=[]
    new=0
    for key,(count,spent) in latest.items():
        old_count,old_spent=previous.get(key,(0,0))
        baseline=D(old_spent)/7
        extra=spent-baseline
        if not old_count:
            new+=1
        if extra<5 or spent<baseline*D('1.5'):
            continue
        if not old_count:
            reason='NEW ACTIVITY | No calls in prior week. Check rollout or routing.'
            flag='NEW'
        else:
            rate=D(old_spent)/old_count
            volume=(count-old_count/D(7))*rate
            price=spent-count*rate
            flag='CALL COST' if price>volume else 'VOLUME'
            hint=('Check duration and model or carrier mix.' if flag=='CALL COST'
                  else 'Check campaign traffic, retries and routing.')
            reason=(f'{flag} | Volume effect {volume:+.2f} USD, average call cost effect '
                    f'{price:+.2f} USD. {hint}')
        alerts.append((extra,key,flag,f'{key}: ${spent:,.2f} vs ${baseline:,.2f}/day '
                       f'({int(count)} calls). {reason}'))
    lines=[f'Vapi | 24h ending {end:%Y-%m-%d %H:%M} UTC | ${total:,.2f} reported | '
           f'{len(latest)} assistants, {new} without prior calls']
    lines.extend(a[3] for a in sorted(alerts,reverse=True))
    if not alerts:
        lines.append('No increase met both thresholds. This does not establish a safe budget.')
    lines.append('Prior seven days vs last 24h. Changes are estimates, not proven waste. External costs may be missing.')
    return ('trend',tuple(sorted((key,flag) for _,key,flag,_ in alerts))), '\n'.join(lines)


def check(token,now):
    end=now.replace(minute=0,second=0,microsecond=0)
    split=end-dt.timedelta(days=1)
    return compare(fetch(token,end,split),fetch(token,split,split-dt.timedelta(days=7)),end)
