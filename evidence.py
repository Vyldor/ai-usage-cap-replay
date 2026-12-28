"""Private read-only checks for independently sourced vendor and quality data."""

from contextlib import closing
from pathlib import Path
import re
import sqlite3


def check(ok):
    if not ok:
        raise ValueError("Check evidence coverage")


def valid_id(k):
    return isinstance(k, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}", k)


def count(*nums):
    check(all(type(n) is int and 0 <= n <= 10**14 for n in nums))


def vendor(db, m):
    totals = db.execute(
        "SELECT invoice_micro,expected_events,complete FROM vendor_close WHERE month=? LIMIT 2",
        (m,),
    ).fetchall()
    check(len(totals) == 1)
    amount, expected, complete = totals[0]
    count(amount, expected, complete)
    check(complete == 1 and 0 < expected <= 500000)
    seen = set()
    cost = 0
    for event, n in db.execute(
        "SELECT event,usd_micro FROM provider_spend WHERE month=? LIMIT 500001", (m,)
    ):
        count(n)
        check(valid_id(event) and event not in seen)
        seen.add(event)
        cost += n
    check(len(seen) == expected)
    return dict(
        events=expected,
        invoice_micro=amount,
        usage_micro=cost,
        difference_micro=amount - cost,
    )


def compare(db, m):
    groups = {}
    controls = {}
    for i, (name, job, a, b, p, q, x, y, limit) in enumerate(
        db.execute(
            "SELECT candidate,job,original_micro,candidate_micro,original_pass,candidate_pass,original_ms,candidate_ms,max_ms FROM comparisons WHERE month=? LIMIT 100001",
            (m,),
        )
    ):
        check(i < 100000 and valid_id(name) and valid_id(job))
        count(a, b, p, q, x, y, limit)
        check(max(p, q) <= 1 and min(x, y, limit) > 0 and a > 0 and b > 0)
        check(controls.setdefault(job, (a, p, x, limit)) == (a, p, x, limit))
        group = groups.setdefault(name, dict(jobs=set(), delta=0, failed=0, slow=0))
        check(job not in group["jobs"])
        group["jobs"].add(job)
        group["delta"] += a - b
        group["failed"] += int(not q)
        group["slow"] += int(y > limit)
    check(groups and len(groups) <= 100)
    output = []
    for name, g in groups.items():
        n = len(g["jobs"])
        good = (
            n == len(controls)
            and n >= 100
            and not g["failed"]
            and not g["slow"]
            and g["delta"] > 0
        )
        output.append(
            dict(
                candidate=name,
                jobs=n,
                failed=g["failed"],
                slow=g["slow"],
                delta_micro=g["delta"],
                review=good,
            )
        )
    return sorted(output, key=lambda x: (not x["review"], -x["delta_micro"]))


def read(path, m):
    uri = Path(path).resolve(strict=True).as_uri() + "?mode=ro"
    result = {}
    with closing(sqlite3.connect(uri, uri=True, timeout=2)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        for name, fn in [("vendor", vendor), ("comparisons", compare)]:
            try:
                result[name] = fn(db, m)
            except (ValueError, TypeError, sqlite3.Error):
                result[name] = None
    return result
