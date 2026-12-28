"""Optional cost checks must not hide a successful invoice check."""

import datetime as dt
from decimal import ROUND_HALF_UP
from decimal import Decimal as D

import voice_watch as voice


def money(x):
    return int((x * 100).quantize(D(1), rounding=ROUND_HALF_UP))


def usage(token, start, end):
    return voice.validate(voice.fetch(token, end, start=start))[0]


def costs(result, plans, now, token, read=usage):
    end = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    start = (end - dt.timedelta(days=1)).replace(day=1)
    following = (end + dt.timedelta(days=32)).replace(day=1)
    current = end.strftime("%Y-%m")
    for period, first, last in [("closed", start, end), ("current", end, now)]:
        try:
            records = read(token, first, last)
        except Exception:
            result[period + "_costs"] = "unavailable"
            continue
        result[period + "_costs"] = "available"
        for p, row in zip(plans, result["accounts"], strict=True):
            if row["state"] == "hold":
                continue
            keys = p["assistants"]
            if not all(k in records for k in keys):
                continue
            spend = sum(records[k][1] for k in keys)
            calls = sum(records[k][0] for k in keys)
            if period == "closed":
                if calls != row["calls"]:
                    row["cost_check"] = "Call counts differ"
                    continue
                row["vapi_cents"] = money(spend)
                row["spread_cents"] = row["gross_cents"] - money(spend)
                row["cost_check"] = (
                    "cost exceeds charges" if row["spread_cents"] < 0 else "covered"
                )
                if D(row["minutes"]) > 0:
                    row["average_cents_per_minute"] = str(
                        (100 * spend / D(row["minutes"])).quantize(D("0.0001"))
                    )
            elif current <= p["through_month"] and now - end >= dt.timedelta(days=3):
                pace = (
                    spend
                    * D((following - end).days)
                    * 86400
                    / D(str((now - end).total_seconds()))
                )
                row["pace_cents"] = money(pace)
                row["pace_over_base_cents"] = max(0, money(pace) - row["base_cents"])
    return result


def flags(result):
    return sorted(
        (
            a["customer"],
            a["state"],
            a.get("difference_cents"),
            a.get("cost_check"),
            bool(a.get("pace_over_base_cents")),
        )
        for a in result["accounts"]
        if a["state"] != "matched"
        or a.get("cost_check") != "covered"
        or a.get("pace_over_base_cents")
    )
