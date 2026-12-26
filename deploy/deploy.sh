#!/usr/bin/env bash
# Update sojip.tech to the latest code on main. Runs ON the server, as the
# sojip user, from /opt/sojip. GitHub Actions calls it after CI passes
# (.github/workflows/deploy.yml); you can also run it by hand:
#
#   cd /opt/sojip && bash deploy/deploy.sh            # deploy origin/main
#   bash deploy/deploy.sh <commit-sha>                 # deploy that commit (must be on main)
#
# Steps: fetch → fast-forward to the commit → backup first if the database
# schema changes → make prod-up (migrations run before the backend starts)
# → wait for the health check → smoke test → tidy old images.
#
# Settings (in .env.production or the environment):
#   SOJIP_AI=1   also start the AI mentor (worker + ollama, the "ai" profile)
set -euo pipefail

# Everything lives in main(), so bash has read the whole script before the
# git merge below replaces this file with a newer version.
main() {
  cd "$(dirname "$0")/.."
  TARGET="${1:-origin/main}"
  ENV_FILE=.env.production
  LOCK=/tmp/sojip-deploy.lock

  [[ -f "$ENV_FILE" ]] || { echo "Missing $ENV_FILE (see docs/DEPLOY_SOJIP_TECH.md)" >&2; exit 1; }
  exec 9>"$LOCK"
  flock -n 9 || { echo "Another deploy is running." >&2; exit 1; }

  env_value() { { grep -E "^$1=" "$ENV_FILE" || true; } | tail -1 | cut -d= -f2- | sed -e 's/^["'\'']//' -e 's/["'\'']$//'; }
  DOMAIN="$(env_value DOMAIN)"
  [[ -n "$DOMAIN" ]] || { echo "DOMAIN is not set in $ENV_FILE" >&2; exit 1; }
  COMPOSE=(docker compose -f docker-compose.prod.yml)
  if [[ "$(env_value SHARED_PROXY)" == "1" ]]; then
    COMPOSE+=(-f docker-compose.shared-proxy.yml)   # another stack's Caddy serves this site
  fi
  COMPOSE+=(--env-file "$ENV_FILE")
  if [[ "${SOJIP_AI:-$(env_value SOJIP_AI)}" == "1" ]]; then
    export COMPOSE_PROFILES=ai
  fi

  echo "==> Fetching"
  git fetch --quiet origin main
  BEFORE="$(git rev-parse HEAD)"
  TARGET_SHA="$(git rev-parse "$TARGET^{commit}")"
  git merge-base --is-ancestor "$TARGET_SHA" origin/main || { echo "$TARGET is not on main; refusing." >&2; exit 1; }
  if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
    echo "The server copy has local edits to tracked files; commit them in the repo instead:" >&2
    git status --short --untracked-files=no >&2
    exit 1
  fi
  git checkout --quiet main
  git merge --quiet --ff-only "$TARGET_SHA"
  AFTER="$(git rev-parse HEAD)"
  echo "    $BEFORE -> $AFTER"

  if [[ "$BEFORE" != "$AFTER" ]] && git diff --name-only "$BEFORE" "$AFTER" | grep -qE '(^|/)(alembic|migrations)/'; then
    if "${COMPOSE[@]}" ps --status running --services 2>/dev/null | grep -qx backup; then
      echo "==> Schema changes in this deploy: taking a backup first"
      make backup-now
    fi
  fi

  echo "==> Building and starting"
  make prod-up

  # Both halves: the backend's health check AND the frontend's home page. The
  # frontend restarts after the backend, so checking only the API let the smoke
  # test run while the pages still returned 502.
  echo "==> Waiting for https://$DOMAIN/api/v1/health and https://$DOMAIN/"
  for i in $(seq 1 60); do
    if curl -fsS --max-time 5 "https://$DOMAIN/api/v1/health" >/dev/null 2>&1 &&
       curl -fsS --max-time 10 -o /dev/null "https://$DOMAIN/" 2>/dev/null; then
      echo "    healthy after $((i * 5))s"
      break
    fi
    if [[ $i -eq 60 ]]; then
      echo "Not healthy after 5 minutes. Recent logs:" >&2
      make prod-ps >&2 || true
      "${COMPOSE[@]}" logs --tail=60 migrate backend frontend >&2 || true
      exit 1
    fi
    sleep 5
  done

  echo "==> Smoke test"
  sh scripts/smoke-test.sh "https://$DOMAIN"

  echo "==> Removing unused images"
  docker image prune -f >/dev/null

  echo "Deployed $(git log -1 --format='%h %s')"
}

main "$@"
