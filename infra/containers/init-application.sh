#!/bin/sh
set -eu
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=app_password="$HOTEL_APP_DB_PASSWORD" --set=ON_ERROR_STOP=1 <<'SQL'
CREATE ROLE hotel_runtime LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEROLE NOCREATEDB NOREPLICATION NOBYPASSRLS;
CREATE SCHEMA hotel_advisor AUTHORIZATION hotel_runtime;
ALTER ROLE hotel_runtime IN DATABASE hotel SET search_path TO hotel_advisor, public;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE EXTENSION vector;
SET ROLE hotel_runtime;
SET search_path TO hotel_advisor, public;
\i /opt/hotel/policy_index.sql
SQL