# Launch checklist

Work top to bottom. Each item says **what**, **how**, and **the command that proves it**. Items marked 👤 need *you*
(a decision, an account, a lawyer, a real server) — the code can't do them. Everything else is already built and tested.

## Stage 0 — what the software already guarantees
Run `make test` (backend), `cd frontend && npm run check:legal check:client check:theme`, `make lint`. CI runs all of these
on every push. If they're green, then: sign-in is rate-limited, reset emails work, people can export/delete/correct their
data, tenants are isolated, deploy config is validated, backups are drilled, and the UI theme, mentor waiting and public
pages are checked.

## Stage 1 — must be done before ANY real person signs up

| # | | What | How | Proof |
|---|---|---|---|---|
| 1 | 👤 | **Legal pages finished** | Fill `frontend/src/lib/legal.ts` (company, address, emails, governing law, regulator, providers, payment + liability wording). Have a lawyer review Terms and Privacy — minors' data is involved. Set `reviewedByCounsel: true`. See [`PRIVACY_AND_DATA.md`](PRIVACY_AND_DATA.md). | `make legal-check` passes |
| 2 | 👤 | **Decide what pricing promises** | The site is in **pilot mode** (`PAYMENTS_ENABLED = false` in `frontend/src/lib/launch.ts`): banner + "Join the pilot", nothing charged. Decide whether the **"first 20 schools get Institution free forever"** line stays — it's a commitment you'll be held to; edit or remove it in the same file. | pricing page reads as you intend |
| 3 | 👤 | **Email works and lands in the inbox** | Choose an SMTP provider, set `SMTP_*`, `FRONTEND_URL`, `SUPPORT_EMAIL`; add **SPF, DKIM, DMARC** DNS records. Send a real password reset to a Gmail *and* an Outlook address; check spam. See [`PLATFORM_ADMIN.md`](PLATFORM_ADMIN.md#email). | reset email arrives in the inbox |
| 4 | 👤 | **Dry run on a real server** | Cheap VPS or a subdomain; follow [`DEPLOYMENT.md`](DEPLOYMENT.md) exactly. The Docker images have never been built by the author — this is where that gets found out. | `scripts/smoke-test.sh https://staging.yourdomain` → 0 failed |
| 5 | 👤 | **Walk it in a real browser** | Use the script below on the staging site — including on a phone. Nobody has used the UI in a browser yet; all checks so far were tests, renders and API calls. | every step in the walkthrough works |
| 6 | 👤 | **Real secrets, no demo data** | `PLATFORM_SEED_PASSWORD='…' make prod-bootstrap`; each admin then uses *Forgot password* to set their own. **Never** run the demo seeds on the real server. | `docker compose … exec postgres psql -U sojip_user -d sojip_db -c "select email from users"` shows only real accounts |
| 7 | 👤 | **Backups off the server, and a restore rehearsed** | Nightly copy of `./backups` elsewhere (rclone/rsync); do one real restore on a scratch machine; start an **erasure log** outside the database ([why](PRIVACY_AND_DATA.md#-after-restoring-a-backup-re-apply-erasures)). | `make backup-now` says "verify ok"; a restore succeeded elsewhere |
| 8 | 👤 | **CI green on GitHub** | Push; watch all jobs, especially `deploy` (image builds) which has never run. Fix what it finds. | all jobs green |
| 9 | 👤 | **Final strict check** | On the launch server, with real config. | `scripts/smoke-test.sh https://yourdomain --strict-legal` → 0 failed |

### Browser walkthrough (item 5) — tick each on desktop and phone
1. Register a new student (must tick the Terms box; the button stays disabled until you do) → sign in → sign out.
2. *Forgot password* → email arrives → link works → old password no longer works.
3. Profile → change name; change email (password + link to the *new* address; old address is notified).
4. Profile → **Download my data** (a JSON file arrives) → **Delete my account** (password + typing DELETE) → you are signed out and can't sign back in.
5. As an admin: People → Add, Edit…, Reset link, Deactivate, Delete… (typed email). Check the activity log reads sensibly.
6. As the platform admin: create an institution, suspend it (its users are cut off at once), reactivate, then delete it (must be suspended; type its code).
   Then, with a test institution suspended: sign in as one of its **students** with the *right* password — you must see the amber "access is paused" notice, not "Invalid credentials" — and with a *wrong* password you must see plain "Invalid credentials". Try it as an **admin** too (it should point to SOJIP support), and while a session is open.
7. Open every dropdown (login institution picker, role selects) and dialog: backgrounds must be readable, not see-through.
8. Idea phase → **Ask the AI Mentor**: you should see a timer and a Cancel button; Cancel works; the page stays responsive meanwhile.
9. Keyboard only (Tab / Enter / Esc) through login and register; zoom to 200%; try a screen reader on login.

## Stage 2 — should be done, but doesn't block a small pilot
- 👤 **Uptime monitoring**: an external check (UptimeRobot, Better Stack…) on `https://yourdomain/api/v1/health`. Optionally run
  `scripts/smoke-test.sh https://yourdomain --quiet` from cron on *another* machine (silent unless something fails).
- 👤 **A monitored support address** (`SUPPORT_EMAIL`, `legal.ts`). A person must read it.
- 👤 **Decide about the AI mentor**: budget 8–16 GB RAM for `qwen3:8b`, or pick a smaller model, or launch without it and say so
  ([`DEPLOYMENT.md`](DEPLOYMENT.md#ai-mentor-speed-why-a-click-can-feel-frozen-and-what-bounds-it-now)). A slow mentor on day one hurts
  more than an honest "coming soon".
- 👤 **Read [`INCIDENT_RESPONSE.md`](INCIDENT_RESPONSE.md)** and fill in the contacts. Confirm your legal notification deadlines *now*.
- 👤 **More accessibility**: an automated scan of the public pages found no issues after two small fixes, but it can't judge colour
  contrast on real pages, keyboard order, or dialogs. Run [axe DevTools](https://www.deque.com/axe/) / Lighthouse in the browser on
  the signed-in screens. Optional re-scan: `cd frontend && npm i --no-save axe-core jsdom && node scripts/a11y-scan.js http://localhost:3001`.

## Stage 3 — can wait until after the pilot
Postgres row-level security · a Content-Security-Policy header (needs browser testing) · frontend test coverage · error tracking
(Sentry) · Terms re-acceptance when they change · audited staff access to student content · narrower GitHub permissions.

## Launch in stages
1. **Staging** — the dry run, with two or three friendly testers. *Exit:* items 4, 5, 8 done; smoke test clean.
2. **Closed pilot** — one trusted school or a small adult group, on an **invite-only** institution. Avoid under-16 individuals until
   your lawyer confirms the consent wording for your country. *Exit:* a week with no data or availability incidents; support
   questions answered within a day; a restore has been rehearsed.
3. **Public** — open self-registration on selected institutions only after the pilot has shaken out the surprises. *Exit:*
   item 9 passes on the production server.

## First week after launch
Daily: `make prod-ps` (anything not `healthy`, especially `backup`), scan `make prod-logs` for `email … FAILED`, `rate limiter unavailable`,
`sign-in blocked`. Weekly: confirm off-site backups arrived; update the erasure log. Keep a list of what users trip over — it's your roadmap.
