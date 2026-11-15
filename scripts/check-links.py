#!/usr/bin/env python3
"""
Check every link the Resource Library shows, against a RUNNING stack, and
say what's wrong with each one that fails.

    python3 scripts/check-links.py

Standard library only; nothing to install. Defaults match docker-compose.dev.yml
(API on :8020, web on :3001, demo teacher in the "alpha" institution).
Override with environment variables:

    API=http://localhost:8020  WEB=http://localhost:3001  \
    TENANT=alpha  EMAIL=teacher@alpha.edu  PASSWORD=password123  \
    python3 scripts/check-links.py

For each card on /resources it checks what the browser would hit:
  * a concept card  -> the page route on the web server AND the data on the API
  * a PDF card      -> the exact URL stored on the card, and that it IS a PDF
Then the Code Library routes. Exit code is 0 only if everything passed.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse

API = os.environ.get("API", "http://localhost:8020").rstrip("/")
WEB = os.environ.get("WEB", "http://localhost:3001").rstrip("/")
TENANT = os.environ.get("TENANT", "alpha")
EMAIL = os.environ.get("EMAIL", "teacher@alpha.edu")
PASSWORD = os.environ.get("PASSWORD", "password123")


def fetch(url, token=None, data=None):
    """-> (status or None, first bytes). Never raises."""
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read(400)
    except urllib.error.HTTPError as e:
        return e.code, e.read(400)
    except Exception as e:  # refused, DNS, timeout...
        return None, str(e).encode()


def fetch_json(url, token=None, data=None):
    """Full-body JSON request (fetch() keeps only the first bytes). Raises on failure."""
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def snippet(body: bytes) -> str:
    return body.decode("utf-8", "replace").replace("\n", " ")[:70]


def main() -> int:
    print(f"API {API}   WEB {WEB}   signing in as {EMAIL} ({TENANT})\n")

    status, body = fetch(f"{API}/api/v1/health")
    if status != 200:
        print(f"STOP: the backend isn't answering at {API} ({status}: {snippet(body)}).")
        print("      Is the stack up?  docker compose -f docker-compose.dev.yml ps")
        return 2
    status, _ = fetch(f"{WEB}/login")
    if status != 200:
        print(f"STOP: the web server isn't answering at {WEB} ({status}).")
        return 2

    try:
        token = fetch_json(
            f"{API}/api/v1/auth/login",
            data={"tenant_slug": TENANT, "email": EMAIL, "password": PASSWORD},
        )["access_token"]
    except Exception as e:
        print(f"STOP: couldn't sign in as {EMAIL} in '{TENANT}': {e}")
        return 2
    resources = fetch_json(f"{API}/api/v1/resources", token)
    print(f"The Resources page lists {len(resources)} cards. Checking each...\n")

    failures: list[tuple[str, str, str]] = []  # (what, where, why)
    checked = 0

    for r in resources:
        url = r.get("external_url")
        label = f'"{r["title"]}"'
        if not url:
            continue  # the card says "not yet linked"; there is no link to break
        if url.startswith("/"):
            # In-app page. The browser needs BOTH the page and its data.
            checked += 1
            s, _ = fetch(f"{WEB}{url}")
            if s != 200:
                failures.append((label, f"{WEB}{url}", f"web server answered {s} - it doesn't have this page"))
            s, b = fetch(f"{API}/api/v1{url}", token)
            if s != 200:
                failures.append((label, f"{API}/api/v1{url}", f"API answered {s}: {snippet(b)}"))
        else:
            checked += 1
            s, b = fetch(url)
            host = urlparse(url).netloc
            if s is None:
                failures.append((label, url, f"couldn't connect to {host}: {snippet(b)}"))
            elif s != 200:
                failures.append((label, url, f"answered {s}: {snippet(b)}"))
            elif not b.startswith(b"%PDF"):
                failures.append((label, url, f"answered 200 but it isn't a PDF: {snippet(b)}"))

    # The Code Library, which the Resources page also links to.
    for path in ("/code-snippets", "/code-snippets/py-numpy", "/concepts/py-numpy"):
        checked += 1
        s, _ = fetch(f"{WEB}{path}")
        if s != 200:
            failures.append(("Code Library page", f"{WEB}{path}", f"web server answered {s}"))
    for path in ("/code-snippets", "/code-snippets/py-numpy"):
        checked += 1
        s, b = fetch(f"{API}/api/v1{path}", token)
        if s != 200:
            failures.append(("Code Library data", f"{API}/api/v1{path}", f"API answered {s}: {snippet(b)}"))

    if not failures:
        print(f"ALL OK - {checked} links checked, every one works.")
        return 0

    print(f"{len(failures)} PROBLEM(S) out of {checked} links:\n")
    for what, where, why in failures:
        print(f"  x {what}\n      {where}\n      -> {why}\n")

    webs = [f for f in failures if "web server" in f[2]]
    apis = [f for f in failures if f[1].startswith(API + "/api")]
    pdfs = [f for f in failures if f[1].endswith(".pdf")]
    print("What that usually means:")
    if webs:
        print("  * 'web server ... doesn't have this page': the running frontend is serving a stale\n"
              "    build cache. Recreate it with a fresh cache:\n"
              "      docker compose -f docker-compose.dev.yml up -d --force-recreate --renew-anon-volumes frontend")
    if apis:
        print("  * 'API answered 404': the running backend doesn't have that route or data. It reloads\n"
              "    on file changes, so check the files are really there, then restart it:\n"
              "      docker compose -f docker-compose.dev.yml restart backend worker")
    if pdfs:
        print("  * a PDF failing: compare the host/port in its URL with where the backend really is.\n"
              "    The address was baked into the card when it was seeded (API_BASE_URL then).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
