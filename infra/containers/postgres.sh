#!/bin/sh
set -eu
if [ ! -s "$PGDATA/PG_VERSION" ]; then
    umask 077
    password_file="$(mktemp)"
    printf '%s\n' "$POSTGRES_PASSWORD" > "$password_file"
    initdb --auth-host=scram-sha-256 --auth-local=trust --username=postgres --pwfile="$password_file" -D "$PGDATA"
    rm -f "$password_file"
    pg_ctl -D "$PGDATA" -o "-c listen_addresses='' -c unix_socket_directories=/tmp" -w start
    createdb -h /tmp -U postgres hotel
    PGHOST=/tmp /bin/sh /opt/hotel/init-application.sh
    pg_ctl -D "$PGDATA" -m fast -w stop
fi
rule="host hotel hotel_runtime samenet scram-sha-256"
if ! grep -Fqx "$rule" "$PGDATA/pg_hba.conf"; then
    printf '%s\n' "$rule" >> "$PGDATA/pg_hba.conf"
fi
exec postgres -D "$PGDATA" -c "listen_addresses=*" -c "unix_socket_directories=/tmp"