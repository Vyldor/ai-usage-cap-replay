"""Reconcile paid accounts and model costs for the latest closed UTC month."""
import argparse
import datetime as dt
import json
from pathlib import Path
import sqlite3
import sys
from plan import UNIT, amount


def usd(x):
    whole, tiny = divmod(abs(x), UNIT)
    return ('-' if x < 0 else '') + f'{whole}.{tiny:08d}'


def periods(today):
    last = today.replace(day=1) - dt.timedelta(days=1)
    first = last.replace(day=1) - dt.timedelta(days=1)
    return first.strftime('%Y-%m'), last.strftime('%Y-%m')


def number(v):
    if type(v) is not int or v < 0:
        raise ValueError('Invalid count')
    return v


def cash(v):
    if not isinstance(v, str):
        raise ValueError('Expected exact decimal USD text')
    return amount(v)


def report(db, month, target):
    if not 0 <= target < 100:
        raise ValueError('Invalid target')
    totals = db.execute('SELECT accounts,units,revenue_usd,ai_usd,other_usd FROM vyldor_totals WHERE month=?', (month,)).fetchall()
    if len(totals) != 1:
        raise ValueError('Expected one independent monthly control total')
    n, units, *sums = totals[0]
    control = [number(n), number(units), *map(cash, sums)]
    if not n:
        raise ValueError('No paid accounts')
    seen = set()
    actual = [0]*5
    losing = gap = idle = at_risk = reduce = fixed = 0
    for account, qty, rev, ai, other in db.execute(
            'SELECT account,units,revenue_usd,ai_usd,other_usd FROM vyldor_monthly WHERE month=?', (month,)):
        if not isinstance(account,str) or not account.strip() or account in seen:
            raise ValueError('Missing or repeated account')
        seen.add(account)
        qty = number(qty)
        rev, ai, other = map(cash, (rev, ai, other))
        if not rev:
            raise ValueError('Expected net positive paid revenue')
        for i, v in enumerate([1, qty, rev, ai, other]):
            actual[i] += v
        idle += qty == 0
        left = rev - ai - other
        losing += left < 0
        gap += max(0, -left)
        budget = rev*(100-target)//100-other
        at_risk += ai > budget
        fixed += budget < 0
        reduce += max(0, ai-max(0,budget))
    if actual != control:
        raise ValueError('Account totals do not reconcile')
    _, _, revenue, spend, direct = actual
    return dict(month=month, payers=n, zero_units=idle, units=units,
                revenue_usd=usd(revenue), ai_usd=usd(spend), other_usd=usd(direct),
                contribution_usd=usd(revenue-spend-direct), losing_accounts=losing,
                loss_gap_usd=usd(gap), below_target=at_risk,
                impossible_with_ai_cuts_alone=fixed,
                hypothetical_ai_reduction_usd=usd(reduce))


def run(path, today, target):
    db = sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True)
    try:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('BEGIN')
        a,b = [report(db,m,target) for m in periods(today)]
        return dict(target_pct=target, previous=a, latest=b,
                    change_in_loss_accounts=b['losing_accounts']-a['losing_accounts'],
                    action=('Review non-AI costs or price' if b['impossible_with_ai_cuts_alone']
                            else 'Review usage before changing limits' if b['below_target']
                            else 'No change indicated by these costs'))
    finally:
        db.close()


def digest(data):
    a,b = data['previous'],data['latest']
    return '\n'.join([
        f"Vyldor | {b['month']} | {b['losing_accounts']} of {b['payers']} paying accounts lost money on listed costs.",
        f"Prior month: {a['losing_accounts']} of {a['payers']}. Current loss gap: USD {b['loss_gap_usd']}.",
        f"Net revenue USD {b['revenue_usd']} less AI USD {b['ai_usd']} and other direct costs USD {b['other_usd']} leaves USD {b['contribution_usd']}.",
        f"{b['zero_units']} payers used zero units. {b['below_target']} fell below the {data['target_pct']}% target.",
        f"Scenario only: cutting AI spend by USD {b['hypothetical_ai_reduction_usd']} across under-target accounts, capped at their AI spend, would still leave {b['impossible_with_ai_cuts_alone']} below target.",
        data['action']+'. No limits applied. No savings attributed.',
    ])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('database')
    p.add_argument('--target', type=int, default=30)
    p.add_argument('--json', action='store_true')
    args = p.parse_args()
    try:
        data = run(args.database, dt.datetime.now(dt.timezone.utc).date(), args.target)
    except (ValueError, sqlite3.Error, OSError):
        sys.exit('No report. Check the read-only database, both closed UTC months, unique accounts, exact USD amounts, control totals and target (0-99).')
    print(json.dumps(data, indent=2) if args.json else digest(data))
