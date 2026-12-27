"""Entry point for isolated Python launched by cron."""
from pathlib import Path
import sys
import runpy

if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root))
    sys.argv[2:3] = ['--target', sys.argv[2], '--require-closed']
    runpy.run_path(str(root/'monitor.py'), run_name='__main__')
