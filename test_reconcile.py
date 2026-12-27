import unittest
from reconcile import demo, reconcile, check


class Matching(unittest.TestCase):
    def setUp(self):
        self.db=demo()
        self.addCleanup(self.db.close)

    def test_base(self):
        a=check(None)
        self.assertEqual(a['cost_per_delivery_usd'],'0.09000000')
        self.assertEqual(a['failed_job_usd'],'0.04000000')
        self.assertEqual(a['duplicate_log_rows'],1)
        self.db.execute('PRAGMA reverse_unordered_selects=ON')
        self.assertEqual(a,dict(simulation=True,**reconcile(self.db)))

    def test_conflict(self):
        self.db.execute("INSERT INTO vy_charges VALUES('p1','a1','0.99')")
        with self.assertRaises(ValueError):
            reconcile(self.db)

    def test_gap(self):
        self.db.execute("UPDATE vy_charges SET attempt_id='unknown' WHERE charge_id='p3'")
        x=reconcile(self.db)
        self.assertEqual(x['unmatched_usd'],'0.04000000')
        self.assertEqual(x['attempts_without_cost'],1)
        self.assertIsNone(x['cost_per_delivery_usd'])
        self.assertIsNone(x['failed_job_usd'])

    def test_same_amount_distinct_items(self):
        self.db.executescript("""
          INSERT INTO vy_charges VALUES ('p4','a1','0.02');
          UPDATE vy_control SET charges=4,usd='0.11';
          UPDATE vy_jobs SET outcome='failed';
        """)
        a=reconcile(self.db)
        self.assertEqual(a['failed_job_usd'],'0.11000000')
        self.assertIsNone(a['cost_per_delivery_usd'])

    def test_control(self):
        self.db.execute("UPDATE vy_control SET usd='0.10'")
        with self.assertRaises(ValueError):
            reconcile(self.db)

    def test_file_roundtrip(self):
        from pathlib import Path
        import sqlite3, tempfile, subprocess, sys
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'sample.db'
            db=sqlite3.connect(path)
            self.db.backup(db)
            db.close()
            before=path.read_bytes()
            self.assertFalse(check(path)['simulation'])
            self.assertEqual(before,path.read_bytes())
            db=sqlite3.connect(path)
            db.execute("UPDATE vy_charges SET attempt_id='lost' WHERE charge_id='p1'")
            db.commit()
            db.close()
            cmd=[sys.executable,str(Path(__file__).with_name('reconcile.py')),'--database',str(path)]
            result=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(result.returncode,2)
            self.assertNotIn('lost',result.stdout)
