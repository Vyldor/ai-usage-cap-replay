import unittest
from reconcile import demo, reconcile

class Coverage(unittest.TestCase):
    def test_equal_totals_hide_missing_attempt(self):
        db=demo()
        self.addCleanup(db.close)
        db.execute("DELETE FROM vy_charges WHERE rowid=4")
        db.execute("UPDATE vy_charges SET attempt_id='a2' WHERE charge_id='p3'")
        report=reconcile(db)
        self.assertEqual(report['provider_usd'],'0.09000000')
        self.assertEqual(report['attempts_without_cost'],1)
        self.assertEqual(report['status'],'unresolved')
        self.assertIsNone(report['cost_per_delivery_usd'])
