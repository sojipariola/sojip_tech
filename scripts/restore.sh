#!/bin/sh
# Restore a backup into a database.
#
#   restore.sh <dump-file> <target-database> [--replace]
#
# Refuses to touch a database that already exists unless you pass --replace
# (which drops it first) — restoring over live data by accident is worse than
# the outage you're recovering from. See docs/DEPLOYMENT.md for the full
# disaster-recovery procedure (stop the app first!).
#
#   env: PGHOST PGUSER PGPASSWORD   (standard libpq variables)
set -eu

[ $# -ge 2 ] || { echo "usage: $0 <dump-file> <target-database> [--replace]" >&2; exit 2; }
dump="$1"; target="$2"; replace="${3:-}"
[ -f "$dump" ] || { echo "no such file: $dump" >&2; exit 2; }

# Verify integrity if a checksum was written alongside.
if [ -f "$dump.sha256" ]; then
  ( cd "$(dirname "$dump")" && sha256sum -c "$(basename "$dump").sha256" >/dev/null ) \
    || { echo "CHECKSUM MISMATCH — this backup is damaged: $dump" >&2; exit 1; }
fi

exists="$(psql -d postgres -Atc "select 1 from pg_database where datname='$target'")"
if [ "$exists" = "1" ]; then
  [ "$replace" = "--replace" ] || { echo "database '$target' already exists; pass --replace to drop and recreate it" >&2; exit 1; }
  psql -d postgres -Atc "drop database \"$target\" with (force)" >/dev/null
fi
psql -d postgres -Atc "create database \"$target\"" >/dev/null

pg_restore --no-owner --no-privileges --exit-on-error --dbname="$target" "$dump"
echo "restored $dump into '$target'"
