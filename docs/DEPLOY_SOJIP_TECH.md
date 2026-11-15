# Putting SOJIP live at sojip.tech

This is the concrete, step-by-step version of [DEPLOYMENT.md](DEPLOYMENT.md)
for one VPS serving **https://sojip.tech**, with automatic deploys from GitHub.
DEPLOYMENT.md stays the reference for backups, restores, the AI mentor and
troubleshooting.

```
git push (main) ──▶ GitHub CI (tests, image builds) ──passes──▶ Deploy workflow ──ssh──▶ VPS /opt/sojip
                                                                                         deploy/deploy.sh
                                                                                         └ make prod-up → Caddy (HTTPS) → sojip.tech
```

## 1. Get a VPS

Any provider works (Hostinger VPS, Hetzner, DigitalOcean…). Choose **Ubuntu 24.04**
and add your SSH key when creating it.

| Running | Size |
|---|---|
| Site without the AI mentor | 2 vCPU, 4 GB RAM, 40 GB disk |
| With the AI mentor (`qwen3:8b` on CPU) | 4+ vCPU, 16 GB RAM, 80 GB disk (8 GB is the bare minimum, and slow) |

The Hostinger KVM 2 (2 vCPU / 8 GB) or larger fits the site comfortably and
leaves room to try the mentor. Check current plans; these are sizing guides.

## 2. Point the domain at it

At whoever manages DNS for sojip.tech, add (replace the address with your VPS's IPv4):

| Type | Name | Value |
|---|---|---|
| A | `@` (sojip.tech) | `203.0.113.10` |
| A | `www` | `203.0.113.10` |

If the VPS has IPv6, add matching `AAAA` records too, or none at all (a wrong
AAAA record breaks certificate issuance). Remove any old parking A/CNAME
records for the same names. Caddy can only get the HTTPS certificate once
these resolve to the server: check with `dig +short sojip.tech`.

## 3. Prepare the server (once)

Copy the setup script up and run it as root:

```bash
scp deploy/vps-setup.sh root@203.0.113.10:
ssh root@203.0.113.10 'bash vps-setup.sh'
```

If the GitHub repository is **private**, run it as
`REPO=git@github.com:sojipariola/sojip_tech.git bash vps-setup.sh` instead. The
first run prints a public key: add it to GitHub → sojip_tech → **Settings →
Deploy keys** (read-only), then run the script again.

It installs Docker, creates the `sojip` user, turns on the firewall (SSH, 80,
443 only), adds swap, enables security updates, clones the code into
`/opt/sojip` and creates `/opt/sojip/.env.production` from the example.

## 4. Fill in the settings

```bash
ssh sojip@203.0.113.10
nano /opt/sojip/.env.production
```

| Setting | Value |
|---|---|
| `DOMAIN` | `sojip.tech` |
| `ACME_EMAIL` | your email (Let's Encrypt expiry notices) |
| `SECRET_KEY` | `python3 -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `POSTGRES_PASSWORD` | `openssl rand -hex 24` |
| `TOKEN_ENCRYPTION_KEY` | see the comment in the file (needs `cryptography`; or generate it on your laptop) |
| `SMTP_*`, `SMTP_FROM` | your email provider, e.g. `SOJIP <no-reply@sojip.tech>` |
| `SUPPORT_EMAIL` | e.g. `help@sojip.tech` |
| `GITHUB_CLIENT_ID/SECRET` | optional; the OAuth app's callback is `https://sojip.tech/api/v1/auth/github/callback` |
| `SOJIP_AI` | add `SOJIP_AI=1` to also run the AI mentor (worker + Ollama) |

Never commit this file; it is git-ignored.

## 5. First deploy

Still as `sojip` on the server:

```bash
cd /opt/sojip
bash deploy/deploy.sh          # build, migrate, start, wait for health, smoke test
PLATFORM_SEED_PASSWORD='a-long-unique-password' make prod-bootstrap
```

The first build takes a while (the backend image carries a LaTeX toolchain).
`prod-bootstrap` creates the plans and the platform accounts
(`admin@sojip.com`, `teacher@sojip.com`, `innovator@sojip.com`), all with that
one password; have each person use *Forgot password* to set their own. Then
open https://sojip.tech, and run the launch check:

```bash
make smoke URL=https://sojip.tech STRICT=1
```

## 6. Automatic deploys

`.github/workflows/deploy.yml` runs after the **CI** workflow succeeds on a
push to `main`, connects to the server over SSH and runs `deploy/deploy.sh`
for exactly the commit CI tested. It does nothing until `VPS_HOST` is set.

1. On your laptop, make a key just for GitHub:
   ```bash
   ssh-keygen -t ed25519 -N "" -C "github-deploy-sojip-tech" -f ~/.ssh/sojip_tech_deploy
   ssh-copy-id -i ~/.ssh/sojip_tech_deploy.pub sojip@203.0.113.10
   ssh-keyscan -t ed25519 203.0.113.10      # copy the output line
   ```
2. GitHub → sojip_tech → **Settings → Secrets and variables → Actions**:
   - Secret `VPS_SSH_KEY`: the contents of `~/.ssh/sojip_tech_deploy` (the private file).
   - Secret `VPS_KNOWN_HOSTS`: the `ssh-keyscan` line.
   - Variable `VPS_USER`: `sojip`.
   - Variable `VPS_HOST`: `203.0.113.10` (set this last; it switches deploys on).
3. Optional: **Settings → Environments → production → Required reviewers**
   makes each deploy wait for your click.
4. Test it: **Actions → Deploy → Run workflow**.

From then on, `git push` to `main` → CI → live in a few minutes. A failed CI
run never deploys. If the new version doesn't become healthy, the job fails
and shows the logs (the database migrations run before the backend starts;
if one fails, the backend stays down; see "Roll back code" in DEPLOYMENT.md).

What `deploy.sh` does, in order: fetch, fast-forward to the commit (refuses
anything not on `main` and stops if someone edited files on the server), take
a backup if the commit touches database migrations, `make prod-up`, wait up to
5 minutes for `/api/v1/health`, run the smoke test, prune old images.

## Day to day

| | |
|---|---|
| Ship a change | `git push` to `main` (or **Run workflow**) |
| Deploy by hand | `ssh sojip@server 'cd /opt/sojip && bash deploy/deploy.sh'` |
| Status / logs | `make prod-ps`, `make prod-logs` |
| Backup now | `make backup-now` (nightly backups run on their own; copy `./backups` off the server too) |
| Change a setting | edit `.env.production`, then `make prod-up` |

## Also running sojip.com?

sojip.com (the shop, `sojip_ecom`) is a separate app on Hostinger web
hosting; see `docs/DEPLOY_HOSTINGER.md` in that repository. The two don't
share servers, databases or DNS records.
