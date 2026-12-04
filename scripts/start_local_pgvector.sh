#!/usr/bin/env bash
set -euo pipefail
project=$(cd "$(dirname "$0")/.." && pwd)
root=/tmp/hotel-revenue-runtime
export LD_LIBRARY_PATH="$root/postgres/usr/lib/x86_64-linux-gnu"
bin="$root/postgres/usr/lib/postgresql/16/bin"
if [[ ${1:-} == --resume ]]; then
  db=$(cat "$root/pgvector-location.txt")
  "$bin/pg_ctl" -D "$db" -l "$db/server.log" -o "-h 127.0.0.1 -p 5547 -k $db" -w start
  exit
fi
mkdir -p "$root/postgres-packages"
cd "$root/postgres-packages"
apt-get download postgresql-16=16.15-0ubuntu0.24.04.1 postgresql-client-16=16.15-0ubuntu0.24.04.1 postgresql-16-pgvector=0.6.0-1 libpq5=16.15-0ubuntu0.24.04.1
for archive in *.deb; do dpkg-deb -x "$archive" "$root/postgres"; done
db=$(mktemp -d "$root/pgvector.XXXXXX")
"$bin/initdb" -D "$db" --auth-local=trust --auth-host=scram-sha-256 --pwfile="$project/data/local/postgres-password" --no-locale --encoding=UTF8 >/dev/null
"$bin/pg_ctl" -D "$db" -l "$db/server.log" -o "-h 127.0.0.1 -p 5547 -k $db" -w start
printf '%s\n' "$db" > "$root/pgvector-location.txt"
"$bin/psql" -h "$db" -p 5547 -d postgres -v ON_ERROR_STOP=1 -f "$project/infra/postgres/policy_index.sql"
