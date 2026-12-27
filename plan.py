"""Find the least restrictive uniform request cap meeting a model margin target."""
import argparse
import json
import re
import sys
from decimal import Decimal

UNIT = 100_000_000


def amount(value):
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,8})?", value):
        raise ValueError("Use nonnegative USD with at most eight decimal places.")
    return int(Decimal(value) * UNIT)


def solve(rows, price, target):
    if price <= 0 or not 0 <= target < 100:
        raise ValueError("Use a positive price and a target from 0 to 99.")
    # Each column holds the cost of the nth request across all accounts.
    costs, counts, losses = [], [], []
    total = calls = n = last = rank = running = 0
    for line, raw in enumerate(rows, 1):
        try:
            account, index, usd = raw.rstrip("\r\n").split("\t")
            if not all(re.fullmatch(r"[1-9][0-9]{0,17}", s) for s in (account, index)):
                raise ValueError
            key, pos, cost = int(account), int(index), amount(usd)
            if key < last or pos != (rank + 1 if key == last else 1):
                raise ValueError
        except ValueError:
            raise ValueError(f"Check row {line}: expected increasing numeric group, consecutive request number and USD separated by tabs.") from None
        if key != last:
            n += 1
            running = 0
            last = key
        rank = pos
        if rank > len(costs):
            costs.append(0)
            counts.append(0)
            losses.append(0)
        costs[rank-1] += cost
        counts[rank-1] += 1
        losses[rank-1] += int(running <= price < running + cost)
        running += cost
        total += cost
        calls += 1
    if not n:
        raise ValueError("No requests received.")
    revenue = n * price
    retained = kept = cap = 0
    for spend, count in zip(costs, counts):
        if (retained + spend) * 100 > revenue * (100 - target):
            break
        retained += spend
        kept += count
        cap += 1
    def money(value):
        return format(Decimal(value) / UNIT, '.8f')
    return dict(active_accounts=n, requests=calls, target_margin_pct=target,
                assumed_revenue_usd=money(revenue), cost_usd=money(total),
                loss_accounts_before=sum(losses),
                status='no_cap_needed' if kept == calls else ('no_positive_cap' if not cap else 'candidate'),
                cap=cap if cap and kept < calls else None,
                requests_blocked=calls-kept if cap else None,
                accounts_affected=counts[cap] if cap and cap < len(counts) else (0 if cap else None),
                model_cost_avoided_usd=money(total-retained) if cap else None,
                loss_accounts_after=sum(losses[:cap]) if cap else None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--price', required=True, help='Net USD per active payer')
    parser.add_argument('--target', type=int, required=True, help='Whole percent, 0 to 99')
    args = parser.parse_args()
    try:
        report = solve(sys.stdin, amount(args.price), args.target)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
