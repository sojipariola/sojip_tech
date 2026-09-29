#!/bin/sh
# Smoke test for a DEPLOYED SOJIP — run it after a deploy, on a staging server
# for the dry run, and (with --quiet) from cron as a basic uptime + config check.
#
#   scripts/smoke-test.sh https://sojip.example.com
#   scripts/smoke-test.sh https://sojip.example.com --strict-legal   # before launch
#   scripts/smoke-test.sh https://sojip.example.com --quiet          # only problems
#
# Exit status: 0 = no failures (warnings allowed), 1 = at least one failure.
# Needs: curl. TLS-certificate checks use openssl if it is installed.
# A private CA (staging with an internal certificate)? Set CURL_CA_BUNDLE=/path/to/ca.pem.
# It only READS: it never signs in, registers, or changes anything.
# ok()/warn()/bad() below always return success, so `A && ok || bad` is a safe if/else here.
# shellcheck disable=SC2015
set -u

BASE=""; STRICT=0; QUIET=0
for arg in "$@"; do
  case "$arg" in
    --strict-legal) STRICT=1 ;;
    --quiet) QUIET=1 ;;
    -h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "unknown option: $arg" >&2; exit 2 ;;
    *) BASE="${arg%/}" ;;
  esac
done
[ -n "$BASE" ] || { echo "usage: $0 <base-url> [--strict-legal] [--quiet]" >&2; exit 2; }
command -v curl >/dev/null 2>&1 || { echo "curl is required" >&2; exit 2; }

PASS=0; WARN=0; FAIL=0
say()  { [ "$QUIET" -eq 1 ] || printf '%s\n' "$1"; }
ok()   { PASS=$((PASS + 1)); say "  ok    $1"; }
warn() { WARN=$((WARN + 1)); printf '  WARN  %s\n' "$1"; }
bad()  { FAIL=$((FAIL + 1)); printf '  FAIL  %s\n' "$1"; }

T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
# Prints the HTTP status (000 if nothing answered) and leaves the reply in $T/body and $T/head.
get() {
  : > "$T/body"; : > "$T/head"
  _c="$(curl -s -m 20 -o "$T/body" -D "$T/head" -w '%{http_code}' "$BASE$1" 2>/dev/null)"
  echo "${_c:-000}"
}

say "SOJIP smoke test: $BASE"

say "Health"
CODE="$(get /api/v1/health)"
if [ "$CODE" = "200" ] && grep -q '"status":"ok"' "$T/body"; then ok "API health is ok (database and Redis reachable)"
else bad "API health: HTTP $CODE — $(head -c 200 "$T/body" 2>/dev/null)"; fi
ENVIRONMENT="$(sed -n 's/.*"environment":"\([a-z]*\)".*/\1/p' "$T/body" | head -n 1)"
if [ "$CODE" = "200" ]; then
  SECS="$(curl -s -m 20 -o /dev/null -w '%{time_total}' "$BASE/api/v1/health" 2>/dev/null || echo 99)"
  case "$SECS" in 0.*|1.*) ok "health answered in ${SECS}s" ;; *) warn "health took ${SECS}s (slow)" ;; esac
fi

say "Pages"
for path in / /login /register /pricing /terms /privacy /contact /sitemap.xml /robots.txt; do
  CODE="$(get "$path")"
  [ "$CODE" = "200" ] && ok "$path" || bad "$path returned HTTP $CODE"
done

say "Legal pages"
LEFT=0; SEEN=0
for path in /terms /privacy /contact; do
  [ "$(get "$path")" = "200" ] || continue        # unreachable pages are already FAILs above
  SEEN=$((SEEN + 1))
  grep -q "not yet reviewed by a lawyer" "$T/body" && LEFT=$((LEFT + 1))
done
if [ "$SEEN" -eq 0 ]; then warn "could not read any legal page, so the Draft-banner check was skipped"
elif [ "$LEFT" -eq 0 ]; then ok "no legal page still shows the Draft banner"
elif [ "$STRICT" -eq 1 ]; then bad "$LEFT legal page(s) still show the Draft banner (finish frontend/src/lib/legal.ts)"
else warn "$LEFT legal page(s) still show the Draft banner — fine for staging, blocks launch (use --strict-legal)"; fi

say "Configuration"
CODE="$(get /docs)"
if [ "$ENVIRONMENT" = "production" ]; then
  [ "$CODE" = "404" ] && ok "API docs are off in production" || bad "/docs returned HTTP $CODE in production (should be 404)"
else warn "environment is '${ENVIRONMENT:-unknown}', not production — skipped the /docs check"; fi
CODE="$(get /api/v1/auth/me)"
[ "$CODE" = "401" ] && ok "protected endpoints refuse anonymous callers (401)" || bad "/api/v1/auth/me returned HTTP $CODE without a login (expected 401)"
CODE="$(get /api/v1/tenants/public)"
[ "$CODE" = "200" ] && ok "public institution list is served" || bad "/api/v1/tenants/public returned HTTP $CODE"

say "Security headers"
HOME_CODE="$(get /)"
hdr() { grep -i "^$1:" "$T/head" | head -n 1 | tr -d '\r'; }
if [ "$HOME_CODE" != "200" ]; then
  bad "cannot check security headers: / returned HTTP $HOME_CODE"
else
[ -n "$(hdr x-content-type-options)" ] && ok "X-Content-Type-Options" || bad "missing X-Content-Type-Options"
[ -n "$(hdr x-frame-options)" ]        && ok "X-Frame-Options"        || bad "missing X-Frame-Options"
[ -n "$(hdr referrer-policy)" ]        && ok "Referrer-Policy"        || bad "missing Referrer-Policy"
[ -n "$(hdr permissions-policy)" ]     && ok "Permissions-Policy"     || warn "missing Permissions-Policy"
[ -z "$(hdr server)" ] && ok "no Server banner" || warn "Server banner is exposed: $(hdr server)"
case "$BASE" in
  https://*) [ -n "$(hdr strict-transport-security)" ] && ok "HSTS" || bad "missing Strict-Transport-Security on HTTPS" ;;
  *) warn "not HTTPS — HSTS and certificate checks skipped (fine for local rehearsal, never for launch)" ;;
esac
fi

case "$BASE" in https://*)
  say "HTTPS"
  HOST="${BASE#https://}"; HOST="${HOST%%/*}"
  PORT=443; NAME="$HOST"
  case "$HOST" in *:*) PORT="${HOST##*:}"; NAME="${HOST%%:*}" ;; esac
  if [ "$PORT" = "443" ]; then
    REDIR="$(curl -s -m 20 -o /dev/null -w '%{http_code} %{redirect_url}' "http://$NAME/" 2>/dev/null || echo '000 ')"
    case "$REDIR" in 30*" https://"*) ok "plain http redirects to https" ;; *) bad "http://$NAME did not redirect to https ($REDIR)" ;; esac
  else
    warn "non-standard HTTPS port $PORT — the http->https redirect check was skipped"
  fi
  if command -v openssl >/dev/null 2>&1; then
    CERT="$(echo | openssl s_client -servername "$NAME" -connect "$NAME:$PORT" 2>/dev/null | openssl x509 2>/dev/null)"
    if [ -z "$CERT" ]; then bad "could not read the TLS certificate"
    elif echo "$CERT" | openssl x509 -noout -checkend 0 >/dev/null 2>&1; then
      echo "$CERT" | openssl x509 -noout -checkend $((14 * 86400)) >/dev/null 2>&1 \
        && ok "TLS certificate is valid for more than 14 days" \
        || bad "TLS certificate expires within 14 days (is automatic renewal failing?)"
    else bad "TLS certificate has EXPIRED"; fi
  else warn "openssl not installed — certificate expiry not checked"; fi
  ;; esac

say "The site's own JavaScript"
get /login >/dev/null
grep -o '/_next/static/[^"]*\.js' "$T/body" | sort -u | head -n 25 > "$T/scripts"
BADJS=0; N=0
while read -r js; do
  N=$((N + 1))
  curl -s -m 20 "$BASE$js" 2>/dev/null | grep -q 'localhost:8020\|127\.0\.0\.1:8020' && { BADJS=$((BADJS + 1)); bad "$js still points at localhost:8020 (frontend built without NEXT_PUBLIC_API_URL)"; }
done < "$T/scripts"
[ "$N" -eq 0 ] && bad "found no scripts to inspect on /login (page unreachable, or the frontend failed to build)"
[ "$N" -gt 0 ] && [ "$BADJS" -eq 0 ] && ok "$N script(s) inspected: none point at the development API address"

echo
if [ "$FAIL" -eq 0 ]; then echo "smoke test: $PASS passed, $WARN warning(s), 0 failed"; exit 0
else echo "smoke test: $PASS passed, $WARN warning(s), $FAIL FAILED"; exit 1; fi
