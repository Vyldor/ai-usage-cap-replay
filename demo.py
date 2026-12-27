"""Generate a private temporary example and run a complete two-month check."""
import datetime as dt
from pathlib import Path
import sqlite3
import tempfile
from monitor import digest, run, periods


def demo():
    today = dt.datetime.now(dt.timezone.utc).date()
    a,b = periods(today)
    with tempfile.TemporaryDirectory() as td:
        path = Path(td)/'example.db'
        db = sqlite3.connect(path)
        try:
            db.executescript("""
                CREATE TABLE vyldor_monthly(month,account,units,revenue_usd,ai_usd,other_usd);
                CREATE TABLE vyldor_totals(month,accounts,units,revenue_usd,ai_usd,other_usd);
                CREATE TABLE vyldor_close(month,billing_final,usage_final);
            """)
            db.executemany('INSERT INTO vyldor_monthly VALUES (?,?,?,?,?,?)', [
                (a,'A',0,'29','0','0'), (a,'B',4,'50','28','1'), (a,'C',1,'10','2','4'),
                (b,'A',0,'29','0','0'), (b,'B',7,'50','62','1'), (b,'C',1,'10','2','9')])
            db.executemany('INSERT INTO vyldor_totals VALUES (?,?,?,?,?,?)', [
                (a,3,5,'89','30','5'), (b,3,8,'89','64','10')])
            db.executemany('INSERT INTO vyldor_close VALUES (?,1,1)',[(a,),(b,)])
            db.commit()
        finally:
            db.close()
        return run(path,today,30,True)


if __name__ == '__main__':
    print('SIMULATION | Fictional payments and usage only.')
    print(digest(demo()))
