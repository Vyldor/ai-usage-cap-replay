import sqlite3
import tempfile
import unittest
from pathlib import Path
import evidence


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "archive.db"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript(Path(__file__).with_name("evidence.sql").read_text())
        self.db.execute("INSERT INTO vendor_close VALUES ('2026-10',2000000,2,1)")
        self.db.executemany(
            "INSERT INTO provider_spend VALUES ('2026-10',?,?)",
            [("a", 1000000), ("b", 900000)],
        )
        self.db.executemany(
            "INSERT INTO comparisons VALUES ('2026-10','new',?,500,300,1,1,120,125,130)",
            [(str(i),) for i in range(100)],
        )

    def scan(self):
        self.db.commit()
        return evidence.read(self.path, "2026-10")

    def test_exact(self):
        r = self.scan()
        self.assertEqual(r["vendor"]["difference_micro"], 100000)
        self.assertTrue(r["comparisons"][0]["review"])
        self.assertEqual(r["comparisons"][0]["delta_micro"], 20000)

    def test_missing(self):
        self.db.execute("DELETE FROM provider_spend WHERE event='a'")
        self.assertIsNone(self.scan()["vendor"])

    def test_latency(self):
        self.db.execute("UPDATE comparisons SET candidate_ms=131 WHERE job='1'")
        self.assertFalse(self.scan()["comparisons"][0]["review"])

    def test_quality(self):
        self.db.execute("UPDATE comparisons SET candidate_pass=0 WHERE job='1'")
        self.assertFalse(self.scan()["comparisons"][0]["review"])

    def test_expensive(self):
        self.db.execute("UPDATE comparisons SET candidate_micro=550")
        self.assertFalse(self.scan()["comparisons"][0]["review"])

    def test_partial(self):
        self.db.execute("DELETE FROM comparisons WHERE job='0'")
        self.assertFalse(self.scan()["comparisons"][0]["review"])
