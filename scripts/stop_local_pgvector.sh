#!/usr/bin/env bash
set -euo pipefail
root=/tmp/hotel-revenue-runtime
export LD_LIBRARY_PATH="$root/postgres/usr/lib/x86_64-linux-gnu"
"$root/postgres/usr/lib/postgresql/16/bin/pg_ctl" -D "$(cat "$root/pgvector-location.txt")" -m fast -w stop
