import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest


class Pipeline(unittest.TestCase):
    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td)/'demo.db'
            cmd = ['bash', str(Path(__file__).with_name('check-month.sh')), str(db), '10', '50']
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertFalse(db.exists())
            con = sqlite3.connect(db)
            con.execute('CREATE TABLE usage_events(account_id, served_at, event_id, cost_usd, plan_id)')
            for i, cost in [(2, 9), (1, 4), (3, 0)]:
                con.execute("INSERT INTO usage_events VALUES('private','2026-11-01',?,?,'standard')", (i, cost))
            con.execute("INSERT INTO usage_events VALUES('other','2026-12-01',1,99,'standard')")
            con.commit()
            data = subprocess.check_output(cmd)
            self.assertNotIn(b'private', data)
            self.assertEqual(json.loads(data)['cap'], 1)
            con.execute('UPDATE usage_events SET cost_usd=NULL')
            con.commit()
            con.close()
            bad = subprocess.run(cmd, capture_output=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(bad.stdout, b'')
