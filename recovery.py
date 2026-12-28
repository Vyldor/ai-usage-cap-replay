"""Read-only Vapi / Stripe reconciliation for closed UTC monthly contracts."""

import datetime as dt
import os
import re
from decimal import ROUND_HALF_UP, localcontext
from decimal import Decimal as D

import voice_watch as voice

UTC = dt.UTC


class Hold(ValueError):
    pass


def require(ok, reason="Incomplete records"):
    if not ok:
        raise Hold(reason)


def month(now):
    end = now.astimezone(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return (end - dt.timedelta(days=1)).replace(day=1), end


def number(x):
    require(
        type(x) in (str, int, D)
        and re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,16})?", str(x)),
        "Invalid quantity",
    )
    return D(x)


def check_plans(plans):
    require(
        type(plans) is list and 0 < len(plans) <= 250, "Select at least one account"
    )
    assistants = set()
    customers = set()
    for p in plans:
        require(
            set(p)
            == {
                "customer",
                "assistants",
                "base",
                "extra",
                "included",
                "grace",
                "cents",
                "from_month",
                "through_month",
            }
        )
        customer = p["customer"]
        require(
            re.fullmatch(r"cus_[A-Za-z0-9]+", customer) and customer not in customers,
            "Duplicate or invalid Stripe customer",
        )
        customers.add(customer)
        require(
            p["base"] != p["extra"]
            and all(
                re.fullmatch(r"price_[A-Za-z0-9]+", p[k]) for k in ("base", "extra")
            ),
            "Check the two Stripe price IDs",
        )
        require(type(p["assistants"]) is list and p["assistants"], "Select assistants")
        for a in p["assistants"]:
            require(
                re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", a) and a not in assistants,
                "Each assistant must belong to one account only",
            )
            assistants.add(a)
        for k in ("from_month", "through_month"):
            require(re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])", p[k]))
        require(p["from_month"] <= p["through_month"], "Invalid contract period")
        require(
            0 < number(p["cents"]) <= 100000
            and number(p["cents"]).as_tuple().exponent >= -4,
            "Check cents per minute",
        )
        number(p["included"])
        number(p["grace"])
    return assistants


def lines(client, customer, start, now, live):
    invoices = client.v1.invoices
    params = {
        "customer": customer,
        "created": {
            "gte": int(start.timestamp()) - 32 * 86400,
            "lte": int(now.timestamp()),
        },
        "limit": 100,
    }
    seen = set()
    for i, invoice in enumerate(invoices.list(params).auto_paging_iter()):
        inv = invoice.to_dict()
        require(
            i < 500
            and inv["customer"] == customer
            and inv["livemode"] is live
            and inv["id"] not in seen
        )
        seen.add(inv["id"])
        if inv["status"] == "void":
            continue
        require(inv["status"] in ("draft", "open", "paid", "uncollectible"))
        page = inv["lines"]
        if page["has_more"] is True:
            rows = (
                row.to_dict()
                for row in invoices.line_items.list(
                    inv["id"], {"limit": 100}
                ).auto_paging_iter()
            )
        else:
            require(page["has_more"] is False)
            rows = page["data"]
        count = 0
        for line in rows:
            count += 1
            require(count <= 5000 and line.get("invoice", inv["id"]) == inv["id"])
            yield inv, line
        require(count == page.get("total_count", count))


def reconcile(p, minutes, rows, start, end):
    a, b = int(start.timestamp()), int(end.timestamp())
    bases = []
    ids = set()
    billed = D(0)
    refs = set()
    gross = base = 0
    draft = False
    for inv, line in rows:
        require(line["id"] not in ids, "Repeated invoice line")
        ids.add(line["id"])
        period = line["period"]
        begin, finish = period["start"], period["end"]
        require(type(begin) is int and type(finish) is int and finish >= begin)
        pricing = line.get("pricing") or {}
        price = (pricing.get("price_details") or {}).get("price")
        if finish < a or (finish == a and begin < a):
            continue
        if begin >= b:
            # Late manual overages with a posting date instead of a service period.
            if price != p["base"]:
                raise Hold("Check later usage charges")
            continue
        require(
            begin == a and finish in (b - 1, b), "Partial period or off-cycle invoice"
        )
        require(price in (p["base"], p["extra"]), "Check unmatched invoice items")
        require(inv["currency"] == line["currency"] == "usd", "Currency mismatch")
        require(
            inv["pre_payment_credit_notes_amount"]
            == inv["post_payment_credit_notes_amount"]
            == 0,
            "Credit note",
        )
        require(
            not inv.get("discounts")
            and not line.get("discount_amounts")
            and not line.get("discounts"),
            "Check discount terms",
        )
        parent = line["parent"]
        require(parent[parent["type"]]["proration"] is False, "Plan change")
        require(type(line["amount"]) is int and line["amount"] >= 0, "Adjustment")
        qty = number(
            line["quantity_decimal"]
            if line.get("quantity_decimal") is not None
            else line["quantity"]
        )
        gross += line["amount"]
        refs.add(inv["id"])
        draft |= inv["status"] == "draft"
        if price == p["base"]:
            require(qty == 1 and line["amount"] > 0, "Check base plan")
            base = line["amount"]
            bases.append(inv["id"])
        else:
            require(
                number(pricing["unit_amount_decimal"]) == number(p["cents"]),
                "Rate mismatch",
            )
            require(
                (qty * number(p["cents"])).quantize(D(1), rounding=ROUND_HALF_UP)
                == line["amount"],
                "Check pricing rules",
            )
            billed += qty
    require(len(bases) == 1, "Expected one monthly base line")
    due = max(D(0), minutes - number(p["included"]) - number(p["grace"]))
    delta = due - billed
    cents = (abs(delta) * number(p["cents"])).quantize(D(1), rounding=ROUND_HALF_UP)
    state = (
        "matched"
        if delta == 0
        else "possible excess"
        if delta < 0
        else "review draft"
        if draft
        else "review shortfall"
    )
    return dict(
        customer=p["customer"],
        state=state,
        minutes=str(minutes),
        expected=str(due),
        billed=str(billed),
        gross_cents=gross,
        base_cents=base,
        difference_minutes=str(delta),
        difference_cents=int(cents),
        invoices=sorted(refs),
    )


def audit(plans, now, client, token, live, fetch=None):
    start, end = month(now)
    label = start.strftime("%Y-%m")
    check_plans(plans)
    require(now >= end + dt.timedelta(days=2), "Waiting for monthly billing to settle")
    data = (fetch or voice.fetch)(token, end, start=start, minutes=True)
    records, total = voice.validate(data)
    covered = set()
    results = []
    for p in plans:
        try:
            require(
                p["from_month"] <= label <= p["through_month"],
                "Reconfirm expired or future terms",
            )
            require(
                all(k in records for k in p["assistants"]), "Missing assistant usage"
            )
            with localcontext() as ctx:
                ctx.prec = 64
                minutes = sum(records[k][1] for k in p["assistants"])
                result = reconcile(
                    p,
                    minutes,
                    lines(client, p["customer"], start, now, live),
                    start,
                    end,
                )
            result["calls"] = int(sum(records[k][0] for k in p["assistants"]))
            covered.update(p["assistants"])
        except Hold as err:
            result = dict(customer=p["customer"], state="hold", reason=str(err))
        except Exception:
            result = dict(
                customer=p["customer"],
                state="hold",
                reason="Check Stripe access and invoice fields",
            )
        results.append(result)
    return dict(
        period=label,
        mode="live" if live else "test",
        accounts=results,
        checked_assistants=len(covered),
        active_assistants=len(records),
        unchecked_minutes=str(sum(records[k][1] for k in records if k not in covered)),
        review_cents=sum(
            r["difference_cents"] for r in results if r["state"] == "review shortfall"
        ),
    )


def connect():
    import stripe

    key = os.environ.get("STRIPE_RESTRICTED_KEY", "")
    token = os.environ.get("VAPI_PRIVATE_KEY", "")
    require(
        re.fullmatch("rk_(live|test)_[a-zA-Z0-9_]{8,}", key) and token,
        "Set a restricted Stripe key and a Vapi private key on this machine",
    )
    client = stripe.StripeClient(
        key, max_network_retries=2, http_client=stripe.RequestsClient(timeout=20)
    )
    return client, token, key.startswith("rk_live_")


def discover(now, client, token, live):
    start, end = month(now)
    records, _ = voice.validate(voice.fetch(token, end, start=start, minutes=True))
    customers = set()
    prices = {}
    params = {"created": {"gte": int(start.timestamp()) - 32 * 86400}, "limit": 100}
    for i, invoice in enumerate(client.v1.invoices.list(params).auto_paging_iter()):
        inv = invoice.to_dict()
        require(
            i < 3000 and inv["livemode"] is live,
            "Check Stripe account or invoice volume",
        )
        if inv["status"] == "void" or inv["currency"] != "usd" or not inv["customer"]:
            continue
        customers.add(inv["customer"])
        for line in inv["lines"]["data"]:
            obj = line.get("pricing") or {}
            price = (obj.get("price_details") or {}).get("price")
            if price:
                rate = obj.get("unit_amount_decimal")
                prices[price] = None if rate is None else str(rate)
    return dict(
        period=start.strftime("%Y-%m"),
        customers=sorted(customers),
        prices=prices,
        assistants={a: str(m) for a, (_, m) in records.items()},
        live=live,
    )


def tagged(now, client, token, live):
    """Use only explicit month-specific contract metadata on Stripe invoices."""
    start, _ = month(now)
    period = start.strftime("%Y-%m")
    by_customer = {}
    params = {"created": {"gte": int(start.timestamp()) - 32 * 86400}, "limit": 100}
    for i, invoice in enumerate(client.v1.invoices.list(params).auto_paging_iter()):
        inv = invoice.to_dict()
        require(
            i < 3000 and inv["livemode"] is live, "Check Stripe mode or invoice volume"
        )
        md = inv.get("metadata") or {}
        if inv["status"] == "void" or md.get("vyldor_month") != period:
            continue
        customer = inv["customer"]
        require(
            inv["currency"] == "usd" and customer, "Check tagged currency and customer"
        )
        p = {
            k: md.get("vyldor_" + k, "")
            for k in ("base", "extra", "included", "grace", "cents")
        }
        p.update(
            customer=customer,
            assistants=sorted(
                x.strip() for x in md.get("vapi_assistant_id", "").split(",")
            ),
            from_month=period,
            through_month=period,
        )
        require(
            by_customer.setdefault(customer, p) == p,
            "Conflicting Stripe contract metadata",
        )
    plans = list(by_customer.values())
    require(
        plans, "No tagged invoices for the last closed month. Use Connect accounts."
    )
    check_plans(plans)
    return plans
