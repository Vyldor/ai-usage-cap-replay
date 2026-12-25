from decimal import Decimal
import json
from pathlib import Path
import unittest

from cap_replay import USD, analyze, cap_from


class TestReplay(unittest.TestCase):
    def test_equal_totals_different_outcomes(self):
        a, b = [
            analyze([[x * USD for x in seq]], 3)
            for seq in ([14, 10, 7, 1], [1, 7, 10, 14])
        ]
        self.assertEqual(a["proportional_usd"], b["proportional_usd"])
        self.assertEqual(Decimal(a["chronological_usd"]), 1)
        self.assertEqual(Decimal(b["chronological_usd"]), 14)
        self.assertEqual(
            [a["remaining_loss_accounts"], b["remaining_loss_accounts"]], [1, 0]
        )

    def test_boundaries(self):
        a = analyze([[29 * USD], [10 * USD, 19 * USD]], 2)
        self.assertEqual(a["affected"], 0)
        self.assertEqual(a["remaining_loss_accounts"], 0)
        self.assertEqual(Decimal(a["chronological_usd"]), 0)
        self.assertEqual(cap_from([[USD // 10, USD // 10]]), 290)
        self.assertEqual(cap_from([[USD * 3]]), 9)
        for case in ([], [[]], [[0.0]], [[1, -1]]):
            with self.assertRaises(ValueError):
                analyze(case, 1)

    def test_published_arithmetic(self):
        r = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(r["sample_request_count"], 1056000)
        self.assertEqual(r["time_ties_at_limit"], 0)
        for w in r["windows"]:
            self.assertEqual(w["first"]["limit"], w["next"]["limit"])
            for row in (w["first"], w["next"]):
                revenue = 29 * row["accounts"]
                direct = Decimal(row["before_cost_usd"]) - Decimal(
                    row["chronological_usd"]
                )
                self.assertEqual(
                    round(100 * (revenue - direct) / revenue, 4),
                    Decimal(row["margin_pct"]),
                )
                self.assertEqual(
                    Decimal(row["difference_usd"]),
                    Decimal(row["chronological_usd"])
                    - Decimal(row["proportional_usd"]),
                )
                self.assertLessEqual(
                    row["remaining_loss_accounts"], row["active_losses_before"]
                )
                self.assertEqual(
                    row["passes_reach"], 5 * row["affected"] <= row["accounts"]
                )
            self.assertFalse(w["next"]["passes_margin"])


if __name__ == "__main__":
    unittest.main()
