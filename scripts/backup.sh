#!/bin/sh
# One database backup. Portable POSIX sh (runs under Alpine's busybox).
#
#   env: PGHOST PGUSER PGPASSWORD PGDATABASE   (standard libpq variables)
#        BACKUP_DIR (default /backups)   BACKUP_KEEP_DAYS (default 14)
#
# Writes  sojip-<UTC timestamp>.dump  (pg_dump custom format, compressed) plus
#   .sha256  a checksum, and
#   .counts  per-table row counts taken right after the dump — verify-backup.sh
#            uses them to prove a restore came back whole.
# A dump is written to a .partial file and only renamed into place once it has
# been proven readable, so a crash can never leave a half-written "backup".
set -eu

BACKUP_DIR="${BACKUP_DIR:-/backups}"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-14}"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
name="sojip-$stamp.dump"
tmp="$BACKUP_DIR/.$name.partial"

mkdir -p "$BACKUP_DIR"
trap 'rm -f "$tmp"' EXIT

pg_dump --format=custom --no-owner --no-privileges --file="$tmp"
pg_restore --list "$tmp" >/dev/null           # unreadable archive => fail here
mv "$tmp" "$BACKUP_DIR/$name"
trap - EXIT

# Row counts of every table, for the restore drill.
{
  psql -Atc "select tablename from pg_tables where schemaname='public' order by 1" | while read -r t; do
    printf '%s %s\n' "$t" "$(psql -Atc "select count(*) from public.\"$t\"")"
  done
} > "$BACKUP_DIR/$name.counts"

( cd "$BACKUP_DIR" && sha256sum "$name" > "$name.sha256" )

# Retention: remove dumps (and their sidecars) older than KEEP_DAYS.
find "$BACKUP_DIR" -name 'sojip-*.dump' -mtime +"$KEEP_DAYS" | while read -r old; do
  rm -f "$old" "$old.sha256" "$old.counts"
done

echo "backup ok: $BACKUP_DIR/$name ($(du -h "$BACKUP_DIR/$name" | cut -f1))"
