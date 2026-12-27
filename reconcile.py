"""Reconcile a closed cohort of logical jobs with itemized provider costs."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
from monitor import cash, usd


def unique(rows):
    records = {}
    repeats = 0
    for key, *data in rows:
        if any(type(x) is not str or not x.strip() for x in [key, *data]):
            raise ValueError
        if key in records:
            if records[key] != data:
                raise ValueError
            repeats += 1
        records[key] = data
    return records, repeats


def reconcile(db):
    jobs, jdup = unique(db.execute('SELECT job_id,outcome FROM vy_jobs'))
    attempts, adup = unique(db.execute('SELECT attempt_id,job_id FROM vy_attempts'))
    ledger, ldup = unique(db.execute('SELECT charge_id,attempt_id,usd FROM vy_charges'))
    if not jobs or any(status not in ('delivered','failed') for status, in jobs.values()):
        raise ValueError
    control = db.execute('SELECT jobs,attempts,charges,usd FROM vy_control').fetchall()
    if len(control)!=1:
        raise ValueError
    *counts,total = control[0]
    if any(type(x) is not int for x in counts) or counts != [len(jobs),len(attempts),len(ledger)]:
        raise ValueError
    billed = {}
    for attempt, value in ledger.values():
        billed[attempt] = billed.get(attempt, 0) + cash(value)
    spend = sum(billed.values())
    if spend != cash(total):
        raise ValueError
    unmatched = sum(cost for key,cost in billed.items() if key not in attempts)
    missing = len(attempts.keys()-billed.keys())
    orphan = len(billed.keys()-attempts.keys())
    by_job = {}
    for attempt,(job,) in attempts.items():
        if job not in jobs:
            raise ValueError
        by_job.setdefault(job,[]).append(billed.get(attempt,0))
    missing_jobs = len(jobs.keys()-by_job.keys())
    complete = not (missing or orphan or missing_jobs)
    delivered = sum(v==['delivered'] for v in jobs.values())
    failed_cost = sum(sum(c) for k,c in by_job.items() if jobs[k]==['failed'])
    return dict(status='matched' if complete else 'unresolved',
                jobs=len(jobs), delivered=delivered, distinct_attempts=len(attempts),
                duplicate_log_rows=jdup+adup+ldup,
                jobs_without_attempts=missing_jobs, attempts_without_cost=missing,
                unmatched_charge_attempt_ids=orphan, unmatched_usd=usd(unmatched),
                provider_usd=usd(spend),
                multi_attempt_jobs=sum(len(c)>1 for c in by_job.values()),
                failed_job_usd=usd(failed_cost) if complete else None,
                cost_per_delivery_usd=usd((2*spend+delivered)//(2*delivered)) if complete and delivered else None)


def demo():
    db=sqlite3.connect(':memory:')
    db.executescript("""
    CREATE TABLE vy_jobs(job_id,outcome);
    CREATE TABLE vy_attempts(attempt_id,job_id);
    CREATE TABLE vy_charges(charge_id,attempt_id,usd);
    CREATE TABLE vy_control(jobs,attempts,charges,usd);
    INSERT INTO vy_jobs VALUES ('A','delivered'), ('B','failed');
    INSERT INTO vy_attempts VALUES ('a1','A'),('a2','A'),('b1','B');
    INSERT INTO vy_charges VALUES ('p1','a1','0.02'),('p2','a2','0.03'),
      ('p3','b1','0.04'),('p2','a2','0.03');
    INSERT INTO vy_control VALUES (2,3,3,'0.09');
    """)
    return db


def check(path):
    db=demo() if path is None else sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        return dict(simulation=path is None,**reconcile(db))
    finally:
        db.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--demo',action='store_true')
    source.add_argument('--database')
    args=parser.parse_args()
    try:
        result=check(args.database)
    except (ValueError,sqlite3.Error,OSError):
        sys.exit('No report. Check IDs, outcomes, exact USD amounts and independent control totals.')
    print(json.dumps(result,indent=2))
    sys.exit(0 if result['status']=='matched' else 2)
