from datetime import date
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from pathlib import Path
from monitor import run, digest, periods


class Monitor(unittest.TestCase):
    def setUp(self):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path = Path(td.name)/'test.db'
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript("""
        CREATE TABLE vyldor_monthly(month,account,units,revenue_usd,ai_usd,other_usd);
        CREATE TABLE vyldor_totals(month,accounts,units,revenue_usd,ai_usd,other_usd);
        INSERT INTO vyldor_monthly VALUES
        ('2026-11','private-A',0,'29','0','0'),
        ('2026-12','private-A',0,'29','0','0'),
        ('2026-12','private-B',7,'50','62','1'),
        ('2026-12','private-C',1,'10','2','9');
        INSERT INTO vyldor_totals VALUES ('2026-11',1,0,'29','0','0'),('2026-12',3,8,'89','64','10');
        """)

    def test_summary(self):
        self.assertEqual(periods(date(2027,1,1)),('2026-11','2026-12'))
        result = run(self.path,date(2027,1,3),30)
        b = result['latest']
        self.assertEqual((b['losing_accounts'], b['zero_units'],b['impossible_with_ai_cuts_alone']), (2,1,1))
        self.assertEqual(b['contribution_usd'],'15.00000000')
        self.assertEqual(b['loss_gap_usd'],'14.00000000')
        self.assertEqual(b['hypothetical_ai_reduction_usd'],'30.00000000')
        self.assertNotIn('private', str(result)+digest(result))

    def test_invalid(self):
        for stmt in ["UPDATE vyldor_monthly SET ai_usd=NULL", "UPDATE vyldor_monthly SET account='x'",
                     "UPDATE vyldor_totals SET units=19", "DELETE FROM vyldor_totals WHERE month='2026-12'"]:
            self.db.execute(stmt)
            self.db.commit()
            with self.assertRaises(ValueError):
                run(self.path,date(2027,1,3),30)
            self.db.executescript('DROP TABLE vyldor_monthly; DROP TABLE vyldor_totals;')
            self.setUp()

    def test_schedule(self):
        from schedule import entry
        import subprocess
        import shlex
        cmd = entry(self.path, 'team@example.org', 30).splitlines()[1].split(' * * ', 1)[1]
        bad = subprocess.run(shlex.split(cmd)[:-1]+['101'], capture_output=True, text=True)
        self.assertIn('No report',bad.stderr)
        self.assertEqual(bad.stdout,'')
        with self.assertRaises(ValueError):
            entry(self.path, 'a@example.org\nOTHER=1', 30)
        from datetime import datetime, timezone
        for orig, current in zip(['2026-11','2026-12'],periods(datetime.now(timezone.utc).date())):
            for tbl in ('vyldor_monthly','vyldor_totals'):
                self.db.execute('UPDATE '+tbl+' SET month=? WHERE month=?', ('x'+current,orig))
        for tbl in ('vyldor_monthly','vyldor_totals'):
            self.db.execute('UPDATE '+tbl+' SET month=substr(month,2)')
        self.db.commit()
        pending = subprocess.run(shlex.split(cmd), capture_output=True, text=True)
        self.assertIn('Waiting for billing', pending.stderr)
        self.assertFalse(pending.stdout)
        self.db.execute('CREATE TABLE vyldor_close AS SELECT month,1 AS billing_final,1 AS usage_final FROM vyldor_totals')
        self.db.commit()
        self.assertIn('2 of 3',subprocess.check_output(shlex.split(cmd),text=True))

    def test_partial_and_corrected(self):
        day = date(2027,1,6)
        self.db.executescript("""
        CREATE TABLE vyldor_close(month,billing_final,usage_final);
        INSERT INTO vyldor_close VALUES ('2026-11',1,1),('2026-12',1,0);
        """)
        self.assertEqual(run(self.path,day,30)['status'],'provisional')
        with self.assertRaises(ValueError):
            run(self.path,day,30,True)
        self.db.executescript("""
        UPDATE vyldor_monthly SET ai_usd='62.046' WHERE account='private-B';
        UPDATE vyldor_totals SET ai_usd='64.046' WHERE month='2026-12';
        UPDATE vyldor_close SET usage_final=1;
        """)
        a=run(self.path,day,30,True)
        self.assertEqual(a['latest']['loss_gap_usd'],'14.04600000')
        self.assertEqual(a,run(self.path,day,30,True))
