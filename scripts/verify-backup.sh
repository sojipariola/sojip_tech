#!/bin/sh
# The restore drill: restore the newest backup into a scratch database and
# check it came back whole. Exits non-zero (and says why) if it did not.
#
#   env: PGHOST PGUSER PGPASSWORD PGDATABASE   BACKUP_DIR (default /backups)
#
# What "whole" means: the archive restores with no errors; the schema version
# (alembic_version) matches the live database; and every table has about the
# number of rows recorded right after the dump (a small allowance covers rows
# written in the seconds between the dump and the count).
set -eu

BACKUP_DIR="${BACKUP_DIR:-/backups}"
scratch="${PGDATABASE}_restore_check"
# Names are UTC timestamps, so the glob's alphabetical order IS chronological
# order and the last match is the newest backup.
dump=""
for f in "$BACKUP_DIR"/sojip-*.dump; do [ -f "$f" ] && dump="$f"; done
[ -n "$dump" ] || { echo "verify FAILED: no backup found in $BACKUP_DIR" >&2; exit 1; }

cleanup() { psql -d postgres -Atc "drop database if exists \"$scratch\" with (force)" >/dev/null 2>&1 || true; }
trap cleanup EXIT

here="$(dirname "$0")"
sh "$here/restore.sh" "$dump" "$scratch" --replace >/dev/null

live_v="$(psql -d "$PGDATABASE" -Atc "select version_num from alembic_version" 2>/dev/null || echo none)"
back_v="$(psql -d "$scratch"   -Atc "select version_num from alembic_version" 2>/dev/null || echo none)"
[ "$live_v" = "$back_v" ] || { echo "verify FAILED: schema version differs (live $live_v, backup $back_v)" >&2; exit 1; }

[ -f "$dump.counts" ] || { echo "verify FAILED: no row-count record for $dump" >&2; exit 1; }
bad=0; total=0; tables=0
while read -r table expected; do
  got="$(psql -d "$scratch" -Atc "select count(*) from public.\"$table\"" 2>/dev/null || echo missing)"
  tables=$((tables + 1))
  if [ "$got" = "missing" ]; then
    echo "verify FAILED: table '$table' is missing from the restore" >&2; bad=1; continue
  fi
  total=$((total + got))
  allow=$((expected / 50)); [ "$allow" -ge 10 ] || allow=10
  if [ "$got" -gt "$expected" ] || [ "$got" -lt $((expected - allow)) ]; then
    echo "verify FAILED: '$table' has $got rows, expected about $expected" >&2; bad=1
  fi
done < "$dump.counts"

[ "$tables" -gt 0 ] || { echo "verify FAILED: the count record is empty" >&2; exit 1; }
[ "$bad" -eq 0 ] || exit 1
echo "verify ok: $(basename "$dump") restored; schema $back_v; $tables tables, $total rows"
