#!/bin/sh
# Seed a fresh database with everything the full demo uses, in dependency order.
#
#   make seed-all
#
# Safe to re-run: every script skips what already exists. Stops at the first
# failure and shows its output, instead of carrying on and leaving a half-seeded
# database that looks fine until you click around.
#
# Defaults run inside the dev backend container. Override to run elsewhere:
#   SEED_PY="python3" TENANT=alpha bash scripts/seed-all.sh   # from backend/
# Plain POSIX sh on purpose: CI lints every script here with `shellcheck -s sh`.
set -eu

PY="${SEED_PY:-docker compose -f docker-compose.dev.yml exec -T backend python}"
TENANT="${TENANT:-alpha}"

run() {
  label="$1"; module="$2"; shift 2
  printf '  %-34s' "$label"
  # $PY is a command line (it may be "docker compose ... python"), so it is split on purpose.
  # shellcheck disable=SC2086
  if out=$($PY -m "app.utils.$module" "$@" 2>&1); then
    echo "ok"
  else
    echo "FAILED"
    echo "$out" | grep -v 'sqlalchemy.engine' | tail -25
    exit 1
  fi
}

echo "Seeding (institution: $TENANT)"
run "demo institutions + accounts"  seed
run "institution admins"            seed_admins
run "platform admin + staff"        seed_platform
run "curriculum PDF resources"      seed_resources
run "demo projects"                 seed_demo_projects
run "more demo projects"            seed_more_projects
run "robotics club students"        seed_alpha_robotics_students
run "bootcamp teacher notes"        seed_bootcamp_notes --tenant "$TENANT"
run "concept guides (Resources)"    seed_concept_resources --tenant "$TENANT"
run "checking the seeded data"        seed_check
echo "Done. Run 'make check-links' to prove the Resources page links work."
