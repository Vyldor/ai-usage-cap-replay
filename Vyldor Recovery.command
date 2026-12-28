#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
export PYTHONNOUSERSITE=1
unset PYTHONPATH PYTHONHOME
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3,11))' 2>/dev/null; then
    echo 'Install Python 3.11 or later from python.org and reopen Vyldor.'
    exit 1
fi
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
if ! .venv/bin/python -c 'import stripe;assert stripe.VERSION=="17.2.0"' 2>/dev/null; then
    .venv/bin/python -m pip install --disable-pip-version-check 'stripe==17.2.0'
fi
exec .venv/bin/python recovery_app.py "$@"
