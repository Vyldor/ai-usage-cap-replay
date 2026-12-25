"""Replay a flat plan against time-ordered, public AI usage. No customer data."""

import argparse
from collections import defaultdict
from decimal import Decimal
import json
from pathlib import Path
import sys

USD = 100_000_000
PRICE = 29 * USD
DATES = ("2026-06", "2026-07", "2026-08")
ROOT = Path(__file__).resolve().parent


def money(units):
    return format(Decimal(units) / USD, ".8f")


def percent(n, total):
    return format(Decimal(n) * 100 / total, ".4f") if total else None


def cap_from(month):
    """Assume zero other costs. Round affordable requests down to two significant digits."""
    spend = sum(sum(row) for row in month)
    if not spend or not month:
        raise ValueError("Need a positive training spend")
    count = sum(map(len, month))
    raw = PRICE * count // spend
    if not raw:
        raise ValueError("Budget cannot cover one average request")
    step = 10 ** max(0, len(str(raw)) - 2)
    return raw // step * step


def analyze(month, limit):
    """Input is one sequence of integer costs per user, sorted from first to last."""
    if type(limit) is not int or limit < 1 or not month:
        raise ValueError(
            "Expected a positive whole number of requests and an active cohort"
        )
    requests = affected = stopped = spend = avg_saved = saved = loss_count = gap = (
        loss_before
    ) = 0
    for series in month:
        if not series or any(type(x) is not int or x < 0 for x in series):
            raise ValueError(
                "Use non-negative integer expenses and at least one request per user"
            )
        count = len(series)
        total = sum(series)
        retained = sum(series[:limit])
        cut = max(0, count - limit)
        requests += count
        stopped += cut
        affected += int(cut > 0)
        spend += total
        saved += total - retained
        # Round per person to the nearest 10^-8 dollar, ties up.
        avg_saved += (2 * total * cut + count) // (2 * count)
        loss_before += int(total > PRICE)
        loss_count += int(retained > PRICE)
        gap += max(0, retained - PRICE)
    n = len(month)
    billed = PRICE * n
    left = billed - spend + saved
    return dict(
        accounts=n,
        events=requests,
        limit=limit,
        blocked=stopped,
        affected=affected,
        affected_pct=percent(affected, n),
        blocked_pct=percent(stopped, requests),
        assumed_revenue_usd=money(billed),
        before_cost_usd=money(spend),
        proportional_usd=money(avg_saved),
        chronological_usd=money(saved),
        difference_usd=money(saved - avg_saved),
        margin_pct=percent(left, billed),
        active_losses_before=loss_before,
        remaining_loss_accounts=loss_count,
        remaining_gap_usd=money(gap),
        passes_margin=left * 2 >= billed,
        passes_loss_share=loss_count * 10 <= n,
        passes_reach=affected * 5 <= n,
    )


def reproduce():
    import public_source

    store = defaultdict(list)

    def accept(mm, user, timestamp, prompt, answer, cached):
        # $1 per million uncached input tokens, $0.10 cached and $4 output.
        store[mm, user].append(
            (timestamp, (prompt - cached) * 100 + cached * 10 + answer * 400)
        )

    scan = public_source.read_trace(observe=accept)
    ordered = defaultdict(list)
    ties = 0
    for (month, _), data in store.items():
        data.sort(key=lambda t: t[0])
        ordered[month].append([x for _, x in data])
    count = sum(len(seq) for month in ordered.values() for seq in month)
    if count != 1056000:
        raise ValueError("Trace coverage changed")
    results = []
    for a, b in zip(DATES, DATES[1:]):
        cap = cap_from(ordered[a])
        ties += sum(
            len(s) > cap and s[cap][0] == s[cap - 1][0]
            for (m, _), s in store.items()
            if m in (a, b)
        )
        results.append(
            dict(
                training=a,
                following=b,
                first=analyze(ordered[a], cap),
                next=analyze(ordered[b], cap),
            )
        )
    return dict(
        source_revision=scan["revision"],
        sample_request_count=count,
        prices="Hypothetical USD. Each active user represents one simulated subscription.",
        time_ties_at_limit=ties,
        windows=results,
    )


def demo():
    # Identical requests, same $32 total, different order.
    print("Four requests, $32 cost, a $29 flat plan and a limit of three.")
    print("All numbers in this first example are invented.")
    for price in [[14, 10, 7, 1], [1, 7, 10, 14]]:
        r = analyze([[n * USD for n in price]], 3)
        print(
            f"{price}   average saving {Decimal(r['proportional_usd']):.2f} USD, "
            f"ordered saving {Decimal(r['chronological_usd']):.2f} USD, margin {r['margin_pct']}%."
        )


def report(result):
    print("\nPublic trace with modeled USD prices. One request consumes one unit.")
    for period in result["windows"]:
        data = period["next"]
        print(
            f"{period['training']} -> {period['following']}   cap {data['limit']:,}   "
            f"{data['affected']}/{data['accounts']} users affected   "
            f"margin {data['margin_pct']}%   loss accounts {data['remaining_loss_accounts']}"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reproduce",
        action="store_true",
        help="Use the pinned public dataset over HTTPS and compare every result.",
    )
    args = parser.parse_args()
    saved = json.loads((ROOT / "results.json").read_text(encoding="utf8"))
    if args.reproduce:
        actual = reproduce()
        if actual != saved:
            print(
                "Different from the included results. Inspect these aggregates.",
                file=sys.stderr,
            )
            print(json.dumps(actual, indent=2))
            return 1
        print("Reproduced every figure.")
        report(actual)
    else:
        demo()
        print("\nReading the included summary. Use --reproduce to recompute it.")
        report(saved)
    return 0


if __name__ == "__main__":
    sys.exit(main())
