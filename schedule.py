"""Print a monthly cron entry. Never install a job or send mail here."""
import argparse
from pathlib import Path
import re
import shlex
import sys


def entry(database, recipient, target):
    if not re.fullmatch(r'[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', recipient):
        raise ValueError('Specify one internal reporting mailbox.')
    if not 0 <= target < 100:
        raise ValueError('Expected a target from 0 to 99.')
    path = Path(database).resolve(strict=True)
    if not path.is_file():
        raise ValueError('Expected an existing database.')
    args = [sys.executable, '-I', str(Path(__file__).resolve().with_name('scheduled.py')), str(path), str(target)]
    cmd = shlex.join(args)
    if any(c in cmd for c in '%\n\r'):
        raise ValueError('Unsupported cron path.')
    return f'MAILTO="{recipient}"\n15 9 5 * * {cmd}\nMAILTO=""'


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('database')
    p.add_argument('recipient')
    p.add_argument('--target', type=int, default=30)
    a = p.parse_args()
    try:
        print(entry(a.database, a.recipient, a.target))
    except (ValueError, OSError):
        p.error('Check the database path, internal mailbox and target.')
