import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    import stripe
except ImportError:
    raise unittest.SkipTest("Install stripe for recovery integration tests")
import recovery as r
from recovery_app import Controller

NOW = dt.datetime(2026, 12, 16, tzinfo=r.UTC)
A, B = [int(x.timestamp()) for x in r.month(NOW)]
PLAN = dict(
    customer="cus_A",
    assistants=["demo-a", "demo-b"],
    base="price_Base",
    extra="price_Use",
    included="20",
    grace="5",
    cents="17",
    from_month="2026-11",
    through_month="2027-01",
)


def line(price, qty, cents):
    return dict(
        id="il_" + price,
        object="line_item",
        currency="usd",
        amount=int(qty * cents),
        quantity_decimal=str(qty),
        period=dict(start=A, end=B),
        pricing=dict(price_details=dict(price=price), unit_amount_decimal=str(cents)),
        parent=dict(
            type="invoice_item_details", invoice_item_details=dict(proration=False)
        ),
    )


def invoice():
    return dict(
        object="invoice",
        id="in_A",
        customer="cus_A",
        currency="usd",
        status="paid",
        livemode=False,
        pre_payment_credit_notes_amount=0,
        post_payment_credit_notes_amount=0,
        lines=dict(
            object="list",
            data=[line("price_Base", 1, 4900), line("price_Use", 10, 17)],
            has_more=False,
            total_count=2,
        ),
    )


def client_for(data):
    class Source(stripe.HTTPClient):
        name = "offline"

        def request(self, method, url, headers=None, post_data=None, **kw):
            if method.lower() != "get" or not url.startswith(
                "https://api.stripe.com/v1/invoices"
            ):
                raise AssertionError("Only read invoices")
            more = False
            if "/lines" in url:
                data_rows = [data["lines"]["data"][int("starting_after=" in url)]]
                more = "starting_after=" not in url
                endpoint = "/v1/invoices/in_A/lines"
            else:
                data_rows = [data]
                endpoint = "/v1/invoices"
            return (
                json.dumps(
                    dict(object="list", data=data_rows, has_more=more, url=endpoint)
                ),
                200,
                {},
            )

    return stripe.StripeClient("rk_test_no_credentials", http_client=Source())


class TestRecovery(unittest.TestCase):
    def setUp(self):
        self.inv = invoice()

    def scan(self, p=PLAN, data=None):
        def provider(token, end, start, minutes):
            self.assertTrue(minutes)
            self.assertEqual((start.timestamp(), end.timestamp()), (A, B))
            return data or r.voice.example()

        return r.audit([p], NOW, client_for(self.inv), "no-token", False, provider)

    def test_shortfall(self):
        out = self.scan()
        self.assertEqual(out["review_cents"], 340)
        self.assertEqual(out["accounts"][0]["expected"], "30")

    def test_real_sdk_paging(self):
        self.inv["lines"]["has_more"] = True
        self.assertEqual(self.scan()["review_cents"], 340)

    def test_missing_line(self):
        self.inv["lines"]["data"].pop()
        self.inv["lines"]["total_count"] = 1
        self.assertEqual(self.scan()["review_cents"], 510)

    def test_hold(self):
        for edit in [
            dict(currency="eur"),
            dict(post_payment_credit_notes_amount=1),
            dict(livemode=True),
            dict(discounts=["di_a"]),
            dict(status="void"),
        ]:
            self.inv = {**invoice(), **edit}
            self.assertEqual(self.scan()["accounts"][0]["state"], "hold")

    def test_plan_change(self):
        self.inv["lines"]["data"][1]["parent"]["invoice_item_details"]["proration"] = (
            True
        )
        self.assertEqual(self.scan()["accounts"][0]["state"], "hold")

    def test_partial(self):
        self.inv["lines"]["data"][1]["period"]["start"] += 1
        self.assertEqual(self.scan()["accounts"][0]["state"], "hold")

    def test_draft(self):
        self.inv["status"] = "draft"
        self.assertEqual(self.scan()["review_cents"], 0)

    def test_coverage(self):
        self.assertEqual(
            self.scan(dict(PLAN, assistants=["demo-a"]))["unchecked_minutes"], "5"
        )
        self.assertEqual(
            self.scan(dict(PLAN, assistants=["unknown"]))["accounts"][0]["state"],
            "hold",
        )

    def test_expired(self):
        p = dict(PLAN, from_month="2025-01", through_month="2026-10")
        self.assertEqual(self.scan(p)["accounts"][0]["state"], "hold")

    def test_duplicate(self):
        with self.assertRaises(r.Hold):
            r.check_plans([PLAN, dict(PLAN, customer="cus_B")])

    def test_excess(self):
        self.assertEqual(
            self.scan(dict(PLAN, included="50"))["accounts"][0]["state"],
            "possible excess",
        )

    def test_fraction(self):
        self.assertEqual(self.scan(dict(PLAN, grace="24.5"))["review_cents"], 9)

    def test_error(self):
        bad = r.voice.example()
        bad[0]["result"][0]["spend"] = 54
        with self.assertRaises(ValueError):
            self.scan(data=bad)

    def test_discovery(self):
        with patch("voice_watch.fetch", return_value=r.voice.example()):
            out = r.discover(NOW, client_for(self.inv), "no-token", False)
            self.assertEqual(out["prices"]["price_Use"], "17")

    @patch("controller.costs", return_value=None)
    def test_restart(self, mock_costs):
        with (
            tempfile.TemporaryDirectory() as d,
            patch("recovery_app.audit", return_value=self.scan()),
        ):
            app = Controller((None, "test", False), Path(d))
            app.action(dict(op="save", plans=[PLAN]))
            self.assertEqual(
                Controller(app.source, Path(d)).action(dict(op="scan"))["review_cents"],
                340,
            )
            self.assertEqual(os.stat(app.path).st_mode & 0o777, 0o600)

    def test_no_full_key(self):
        with (
            patch.dict(
                os.environ,
                STRIPE_RESTRICTED_KEY="sk_live_doNotUse",
                VAPI_PRIVATE_KEY="abc",
            ),
            self.assertRaises(r.Hold),
        ):
            r.connect()

    def test_costs(self):
        import controller

        data = self.scan()

        def spend(token, start, end):
            return {"demo-a": (80, r.D("55")), "demo-b": (20, r.D("3"))}

        controller.costs(data, [PLAN], NOW, None, spend)
        row = data["accounts"][0]
        self.assertEqual(row["spread_cents"], -730)
        self.assertEqual(row["pace_cents"], 11987)
        self.assertTrue(controller.flags(data))

    def test_mismatch(self):
        import controller

        data = self.scan()
        controller.costs(
            data, [PLAN], NOW, None, lambda *a: {"demo-a": (1, 1), "demo-b": (1, 1)}
        )
        self.assertNotIn("spread_cents", data["accounts"][0])

    def test_down(self):
        import controller

        data = self.scan()
        controller.costs(data, [PLAN], NOW, None, lambda *a: 1 / 0)
        self.assertEqual(data["closed_costs"], "unavailable")
        self.assertEqual(data["review_cents"], 340)

    def test_auto(self):
        self.inv["metadata"] = {
            "vyldor_month": "2026-11",
            "vapi_assistant_id": "demo-a,demo-b",
            **{
                "vyldor_" + k: PLAN[k]
                for k in ("base", "extra", "included", "grace", "cents")
            },
        }
        plans = r.tagged(NOW, client_for(self.inv), None, False)
        self.assertEqual(self.scan(plans[0])["review_cents"], 340)
        self.inv["metadata"]["vyldor_month"] = "2026-10"
        with self.assertRaises(r.Hold):
            r.tagged(NOW, client_for(self.inv), None, False)

    def test_no_inferred_plan(self):
        with self.assertRaises(r.Hold):
            r.tagged(NOW, client_for(self.inv), None, False)
