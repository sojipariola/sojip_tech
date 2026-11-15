# Deploying SOJIP

A single-server production setup: one machine, Docker Compose, automatic HTTPS.

```
                 internet
                    │  80 / 443  (the ONLY published ports)
              ┌─────▼─────┐
              │   Caddy   │  HTTPS certificate (Let's Encrypt), security headers, gzip,
              └─────┬─────┘  10MB request cap, /api|/media|/static → backend, rest → frontend
        ┌───────────┴───────────┐
   ┌────▼─────┐           ┌─────▼─────┐        internal network only:
   │ frontend │           │  backend  │──────► postgres   redis   (ollama, optional)
   │ Next.js  │           │  FastAPI  │
   └──────────┘           └───────────┘   migrate (one-shot, runs first)   backup (nightly + restore drill)
```

One domain serves the site *and* the API (same origin, so no CORS and one certificate).

**Going live at sojip.tech?** Follow [DEPLOY_SOJIP_TECH.md](DEPLOY_SOJIP_TECH.md): server setup
script, DNS, first deploy and automatic deploys from GitHub after CI passes.

## What has and hasn't been verified

Read this before trusting the rest. The files were written and tested on a machine
**without a Docker daemon**, so the container images have never been built by the author.

| Verified by running it | How |
|---|---|
| Compose file parses; every required secret stops the deploy with a clear message when missing; only Caddy publishes ports; the backend waits for migrations to *succeed*; the AI profile is opt-in | real `docker compose config` |
| Caddyfile is valid, and a typo in it is rejected | real `caddy validate` |
| The whole stack behaves correctly *when run together*: routing, `/docs` off in production, security headers, gzip, no `Server` banner, PDFs and avatars served through the proxy, the 10MB cap (413) and the app's own 5MB avatar cap (400) | production-mode backend + the standalone Next.js build + real Caddy loading the **same** `routes.caddy` |
| `TRUSTED_PROXY_HOPS=1` behind Caddy is right: a forged `X-Forwarded-For` does not fool the sign-in rate limiter | same rehearsal, inspecting Redis |
| The production API URL is compiled into the frontend bundle (and the dev default is not) | production build, grepped |
| Backup, restore, and the restore drill — including damaged/truncated backups, missing data, wrong schema version, refusal to overwrite a live database, retention, and the scheduler | run for real against Postgres under **busybox** (Alpine's shell) |
| The plans-only seed produces byte-identical plans to the original seed | database diff |

| **Not** verified here — first real run will tell you | Covered by |
|---|---|
| `docker build` of the two images; that they run as non-root; that the PDF toolchain is present | the `deploy` job in `.github/workflows/ci.yml` builds and checks them on every push |
| Certificate issuance/renewal, HTTP/3 | needs a real domain — watch `docker compose logs caddy` on first start |
| Startup ordering and health checks at runtime; the backup service turning "unhealthy" | `make prod-ps` after deploy |
| `media` volume ownership for avatar uploads | upload an avatar on first deploy |
| Log rotation, the `ai` profile, a real SMTP provider | first deploy |

**Do a full dry run on a cheap server (or a subdomain) before pointing real users at it.**

The ordered list of everything to do before launch is [`LAUNCH_CHECKLIST.md`](LAUNCH_CHECKLIST.md); after each deploy run
`make smoke URL=https://yourdomain` (read-only: health, pages, headers, TLS, and that the frontend wasn't built with the dev API address).
If something goes wrong: [`INCIDENT_RESPONSE.md`](INCIDENT_RESPONSE.md).

## Before you start

* **A server**: Linux with Docker + the Compose plugin. Without the AI mentor, 2 vCPU / 4GB RAM
  and ~30GB disk is comfortable (the backend image is large — it carries a LaTeX toolchain for PDFs).
  *With* the AI mentor (`qwen3:8b`), plan on 8–16GB RAM, and expect CPU inference to be slow.
  (Check your host's current plans; these are sizing guidelines, not quotes.)
### AI mentor speed (why a click can feel "frozen", and what bounds it now)

A big model on a computer without a GPU is slow, and Ollama serves one big-model request at a time. Three things used
to make that feel like the whole app freezing, and are now bounded:

| Was | Now |
|---|---|
| One model call could wait **300 s, retried 3×** (~15 min) before any error | `AI_TIMEOUT_SECONDS=120`, and a timeout is **never retried** (only "can't connect" is) |
| Every call could generate **2,048 tokens** | capped at `AI_MAX_TOKENS` (1024); the plan/code/diagram callers ask for more explicitly |
| Extra clicks **queued** behind a slow one, indefinitely | `AI_MAX_CONCURRENT=1`; others wait ≤ `AI_QUEUE_WAIT_SECONDS=10`, then get "the mentor is busy" (and the gate falls back to "evaluated without AI") |
| A spinner with no end and no exit; the browser could exhaust its ~6 connections on hung requests | the panel shows elapsed time, honest wording that escalates, a **Cancel** button, a 140 s browser ceiling, and aborts on navigation |
| The model unloaded after 5 idle minutes, so the *next* click paid 30–120 s to reload it | `OLLAMA_KEEP_ALIVE=30m` |

**The real fix on a machine without a GPU is a smaller model.** In `.env`: `OLLAMA_MODEL=qwen3:4b` (about half the
memory, roughly twice as fast) or `qwen3:1.7b` (quick, weaker answers), then `docker compose ... exec ollama ollama pull <model>`.
An 8B model wants ~6 GB RAM *for itself*: on a laptop with 8 GB the whole machine can swap and stall, which no timeout in
this app can fix. If the machine itself freezes, check Docker's memory limit and pick a smaller model, or stop the
container (`docker compose -f docker-compose.dev.yml stop ollama`) when you're not using the mentor.
The busy limit is **per API worker** (production runs two), so two calls can run at once there.

### Testing on a machine with a GPU

`docker-compose.dev.yml` and `docker-compose.prod.yml` do **not** pass a GPU into the `ollama` container by
default — Docker never exposes a host GPU to a container unless a compose file or `--gpus` flag asks for it, so
"the box has a GPU" is not enough on its own. Layer `docker-compose.gpu.yml` on top of whichever base file you're using:

```bash
# Before touching sojip at all: confirm Docker itself can see the GPU.
nvidia-smi                                                              # on the host
docker run --rm --gpus all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi  # in a container

# Dev:
docker compose -f docker-compose.dev.yml -f docker-compose.gpu.yml up -d
# Prod (ollama is behind the "ai" profile there):
docker compose -f docker-compose.prod.yml -f docker-compose.gpu.yml --profile ai up -d

# Confirm Ollama itself detected the GPU (it logs this at startup):
docker compose logs ollama | grep -i -E "gpu|cuda|vram"
```

If either `nvidia-smi` command fails, that's a host/Docker problem — fix it there before suspecting sojip.
`docker-compose.gpu.yml` itself has the install steps for the NVIDIA Container Toolkit if you haven't set that up yet.

Before changing `OLLAMA_MODEL` based on a GPU test, measure it rather than going by feel: `scripts/benchmark_ai.sh`
sends a realistic prompt straight to Ollama (bypassing the app entirely) and times it, so you can compare CPU vs.
GPU, and model sizes, as plain numbers:

```bash
scripts/benchmark_ai.sh http://localhost:11434 qwen3:8b 5
scripts/benchmark_ai.sh http://localhost:11434 qwen3:4b 5
```

Run the *warm* numbers (the script's first call always pays the one-time model-load cost — that's expected, not a
regression). Whichever model clears a few-second response time on your target hardware is the one to ship as the
default in `.env` (dev) and `.env.production` (prod) — and update the table above if the numbers meaningfully change
what you'd recommend to someone reading this later.

* **The AI mentor and hosted APIs**: the backend talks to an OpenAI-style `/chat/completions` endpoint
  **without an API key**, so it works with Ollama/vLLM but *not* with hosted services that require a key.
  Supporting one is a small code change, not configuration. Without the mentor, AI-assisted features
  fail gracefully but won't work — decide whether launch needs them.
* **A domain** with an A/AAAA record (and `www`) pointing at the server; ports **80 and 443** open.
* **An SMTP provider** for password-reset email — see [`PLATFORM_ADMIN.md`](PLATFORM_ADMIN.md#email),
  including the SPF/DKIM/DMARC DNS records without which reset emails land in spam.
* Firewall: allow only SSH, 80, 443/tcp and 443/udp (`ufw allow OpenSSH; ufw allow 80,443/tcp; ufw allow 443/udp; ufw enable`),
  SSH keys only, automatic security updates on.

## First deploy

```bash
git clone <your repo> /opt/sojip && cd /opt/sojip
cp .env.production.example .env.production
$EDITOR .env.production          # fill in EVERY value; generate the secrets as the comments say
make prod-up                     # builds both images, migrates the database, starts everything
make prod-ps                     # everything should become "healthy"
```

The site refuses to start with unsafe settings (development secret key, `localhost` URLs, …) and
tells you which — that's the safety net working. Then create the plans and the platform accounts:

```bash
PLATFORM_SEED_PASSWORD='a-long-unique-password' make prod-bootstrap
```

This creates the SOJIP tenant with `admin@sojip.com` (the platform admin), `teacher@sojip.com`,
`innovator@sojip.com`, and the Gamma institution. **They all share that one password**, so have each
person use *Forgot password* to choose their own. The seed refuses the built-in development password
in production. Never run the demo seed (`app.utils.seed`) on a real server: it creates fake schools and students.

## Day to day

| | |
|---|---|
| Deploy an update | `git pull && make prod-up` — the one-shot `migrate` service upgrades the schema first; if it fails, the backend does **not** start |
| Status / health | `make prod-ps`; the API answers `https://<domain>/api/v1/health` (checks the database *and* Redis) |
| Logs | `make prod-logs` (rotated: 5 × 10MB per service) |
| Roll back code | `git checkout <previous tag> && make prod-up`. Migrations only go forward, so **take a backup before any deploy that changes the schema**: `make backup-now` |
| Unlock a rate-limited person | see "Sign-in throttling" in `PLATFORM_ADMIN.md` |

## Backups

Every night at `BACKUP_HOUR_UTC` (and once at first start) the `backup` service:

1. dumps the database to `./backups/sojip-<UTC time>.dump` (+ a checksum + per-table row counts),
2. runs a **restore drill**: restores that dump into a scratch database and checks it came back whole
   (restores cleanly, same schema version, row counts match) — then deletes the scratch database,
3. deletes backups older than `BACKUP_KEEP_DAYS`.

If no good backup exists for ~26 hours the service shows **unhealthy** in `make prod-ps`.

**A backup on the same disk does not protect you from losing the server.** Copy `./backups` somewhere else
every night, e.g. from the *host's* crontab (rclone must be installed and configured for your storage —
S3, Backblaze B2, another server…; this line has not been run by the author):

```
30 3 * * *  rclone copy /opt/sojip/backups remote:sojip-backups --include 'sojip-*'
```

**Not in the database backup:** uploaded avatars (Docker volume `sojip_media`) and the TLS certificates
(`sojip_caddy_data`; re-issued automatically). Avatars are low-stakes, but to keep them:
`docker run --rm -v sojip_media:/m -v "$PWD/backups":/b alpine tar czf /b/media-$(date +%F).tgz -C /m .`

### Restoring (disaster recovery)

Same server, database damaged or wrong:

```bash
P="docker compose -f docker-compose.prod.yml --env-file .env.production"
$P stop caddy frontend backend                       # stop everything that writes
ls backups/                                           # pick a dump
$P exec backup sh /scripts/restore.sh /backups/sojip-YYYYMMDDTHHMMSSZ.dump sojip_db --replace
$P run --rm migrate                                   # brings the schema to current if the dump is older
make prod-up
```

New server: do "First deploy" up to `docker compose … up -d postgres`, copy your dumps into `./backups/`,
run the `restore.sh` line above, then `make prod-up`. **Do not run `prod-bootstrap`** — the accounts come back with the data.

`restore.sh` verifies the checksum first and refuses to touch an existing database without `--replace`.

> **⚠ A restore brings back anyone erased since that backup**, including the record that they were erased. After *any* restore, re-apply every erasure dated after the backup from your external erasure log — see [`PRIVACY_AND_DATA.md`](PRIVACY_AND_DATA.md#-after-restoring-a-backup-re-apply-erasures).
**Rehearse this once on a scratch server before you need it.** Only a restore proves a backup.

## What to watch

* `make prod-ps` — anything not `healthy`, especially `backup`.
* Backend logs for: `email … FAILED` / `email is not configured` (reset emails not going out),
  `rate limiter unavailable` (Redis down — sign-in still works but is unthrottled),
  `sign-in blocked` (someone is being throttled or attacked).
* An external uptime check on `https://<domain>/api/v1/health` (UptimeRobot, Better Stack, …) — the server
  can't tell you it's down.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `make prod-up` stops with "required variable … is missing" | a value is empty in `.env.production` |
| Backend exits with "Refusing to start with ENVIRONMENT=production and unsafe settings" | the message lists exactly what to fix |
| Browser shows a certificate warning / Caddy logs ACME errors | DNS doesn't point at this server yet, or ports 80/443 are blocked |
| 502 from the site | backend isn't healthy: `docker compose … logs migrate backend` (a failed migration shows here) |
| Every visitor gets "Too many failed sign-in attempts" | `TRUSTED_PROXY_HOPS` isn't `1`, so everyone shares Caddy's address (the compose file sets it) |
| Frontend calls `localhost:8020` | the frontend image was built without `NEXT_PUBLIC_API_URL` — it is compiled in at build time; rebuild (`make prod-up` passes it) |
| Password-reset emails don't arrive | `SMTP_*` unset or wrong — see the backend log; then SPF/DKIM |

## Not done yet (be aware)

* **Content-Security-Policy** header — needs testing in a real browser against the Next.js app; the other security headers are set.
* **Postgres row-level security** as a second line of defence for tenant isolation.
* **Container hardening** beyond non-root + `no-new-privileges` (read-only filesystems, dropped capabilities) — untested, so left out.
* **Automatic off-site backups** — needs your storage credentials; see above.
* **The Terms/Privacy pages are drafts.** They're written and linked, but need your details filled in and a lawyer's review — `make legal-check` fails until they are. See [`PRIVACY_AND_DATA.md`](PRIVACY_AND_DATA.md).
