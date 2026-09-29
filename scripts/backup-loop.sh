#!/bin/sh
# Runs inside the `backup` container: a backup + restore drill once a day at
# BACKUP_HOUR_UTC, and one immediately at start-up if none exists from the last
# 24 hours. A failure is logged loudly and retried the next day; the
# container's health check goes red if no good backup exists for ~26 hours.
set -u
BACKUP_DIR="${BACKUP_DIR:-/backups}"
HOUR="${BACKUP_HOUR_UTC:-02}"
# Overridable so the schedule can be rehearsed in seconds rather than days.
STARTUP_DELAY="${BACKUP_STARTUP_DELAY:-20}"
INTERVAL="${BACKUP_CHECK_INTERVAL:-60}"
here="$(dirname "$0")"
mkdir -p "$BACKUP_DIR"

run_once() {
  echo "$(date -u +%FT%TZ) starting backup"
  if sh "$here/backup.sh" && sh "$here/verify-backup.sh"; then
    date -u +%F > "$BACKUP_DIR/.last-run"
    echo "$(date -u +%FT%TZ) backup + restore drill OK"
  else
    echo "$(date -u +%FT%TZ) ERROR: backup or restore drill FAILED — check the lines above" >&2
    date -u +%F > "$BACKUP_DIR/.last-run"   # don't retry every minute; try again tomorrow
  fi
}

if ! find "$BACKUP_DIR" -name 'sojip-*.dump' -mmin -1440 2>/dev/null | grep -q .; then
  sleep "$STARTUP_DELAY"   # let Postgres finish starting
  run_once
fi

while true; do
  sleep "$INTERVAL"
  if [ "$(date -u +%H)" = "$HOUR" ] && [ "$(cat "$BACKUP_DIR/.last-run" 2>/dev/null)" != "$(date -u +%F)" ]; then
    run_once
  fi
done
