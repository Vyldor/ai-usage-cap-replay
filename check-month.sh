#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $# != 3 ]]; then
  echo 'Usage: bash check-month.sh /absolute/path/to/usage.db PRICE TARGET' >&2
  exit 2
fi
# Do not release a partial answer if the database process fails.
result=$(sqlite3 -readonly -batch -bail -noheader -tabs "$1" < month.sql | python3 plan.py --price "$2" --target "$3")
printf '%s\n' "$result"
