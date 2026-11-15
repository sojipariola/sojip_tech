# Platform administration & access model

How SOJIP separates the company's operators, each institution's admins, and
everyone else. Written down because these are decisions, not accidents.

## The accounts

| Account | Lives in | Is | Can |
|---|---|---|---|
| `admin@sojip.com` | `sojip` tenant | **Platform admin** (`users.is_platform_admin`) | Everything below, plus the cross-tenant console at `/platform` |
| `teacher@sojip.com` | `sojip` tenant | teacher | See the students **of the sojip tenant** (people who sign up directly). Not other institutions' students. |
| `innovator@sojip.com` | `sojip` tenant | innovator | Use the platform as an expert / tester; sees only their own projects |
| `admin@alpha.edu`, `admin@beta.io`, `admin@gamma.co.uk` | their own tenant | institution admin | Manage **their own** people and settings only |

`gamma` is "Group of Professional Forex Traders" (invite-only, free plan for now).

## What each level can do

**Platform admin** (`/platform`, API `/api/v1/platform/*`):
list every institution with plan, size, registration date and status;
provision an institution + its first admin; suspend / reactivate; change a
plan; set an institution's sign-up policy; list an institution's people and
issue a password-reset link (to recover a locked-out admin).
Only a platform admin can put an institution on a **paid** plan, edit the
plans themselves (price, limits), or read another institution's subscription.
An institution admin can still move their own institution down to the free
plan. (There is no payment step yet, so letting an institution pick its own
paid plan would be a free upgrade.)

**Institution admin** (`/admin/users`, API `/api/v1/admin/*`): create accounts
in any role, change roles, deactivate, issue reset links, choose open vs
invite-only sign-up. Scoped to their own tenant by construction — there is no
way to name another tenant.

**Everyone else**: their own projects (students, innovators) or their whole
institution's projects and roster (teachers).

## Deliberate limits — please don't "fix" these

* **The platform admin cannot read a student's work.** No endpoint returns a
  project, canvas or note across tenants; `/platform` returns account metadata
  only (a test asserts this). Minors' data is involved. If support ever needs
  content access, build it as an explicit, audited action — not a quiet query.
* **No "edit any row" console.** "Managing the central database" means the
  named operations above. Backups, migrations and `psql` are ops tooling.
* **`is_platform_admin` can't be granted through the API.** Only
  `python -m app.utils.seed_platform` or a direct DB change sets it. It's
  re-read from the database on every request, so revoking it is immediate, and
  it also requires `role = admin`.
* **Teacher/admin can't be self-selected.** Registration only allows student
  and innovator; staff accounts come from an institution admin. (Previously
  anyone who knew a slug could register as its admin.)
* **Isolation is a shared database with tenant filtering**, not one database
  per institution. Add Postgres row-level security as a backstop before
  launch (the `Tenant` model already anticipates it).

## Correcting someone's details

People change their own name and (with a confirmation link) their email from their profile. An institution admin can
also fix a misspelt name or mistyped email: People → **Edit…**. The person is not emailed automatically, and reset links
already sent to the old address stop working. See [`PRIVACY_AND_DATA.md`](PRIVACY_AND_DATA.md#changing-an-email-address-why-it-isnt-instant).
`SUPPORT_EMAIL` (optional) is named in the "your email was changed" notice; without it the notice points people to their
administrator.

## Erasure and data export

People can download their data and delete their own account (Profile → *Your data*); an institution admin can erase
someone in their institution (People → Delete…, typing the person's email); and the platform can close an institution
(it must be **suspended first**, and you type its code). Erasure is immediate, redacts the person from the audit log,
removes avatar files and asks GitHub to revoke their token. Only backups keep copies (14 days). The only active admin of
an institution and platform admins can't be erased. Full detail, including **what to do after restoring a backup**:
[`PRIVACY_AND_DATA.md`](PRIVACY_AND_DATA.md).

## Suspension and lockout

Suspending a tenant or deactivating a user takes effect on the **next
request**, not when their 24-hour token expires (`get_current_user` re-checks
both every time). A platform admin can't suspend their own tenant; a tenant
can't be left with no active admin; admins can't demote or deactivate
themselves.

### What people see when they can't come in

Suspending an institution, or deactivating a person, used to look to them like a broken password. Now they are told, plainly:

| Situation | What they see |
|---|---|
| **Wrong password** (any institution, suspended or not) | `Invalid credentials` — identical, so the login form can't be used by strangers to learn which institutions are suspended |
| **Right password, institution suspended** | An amber notice: *"Your institution's access to SOJIP is currently suspended. Your work hasn't been deleted."* A student or teacher is told to **contact their institution's administrator**; an administrator is told to **contact SOJIP support** |
| **Right password, account deactivated** | *"Your account has been deactivated by your institution's administrator…"* (an admin is told to ask another admin, or SOJIP support) |
| **Signed in when it happens** | Instead of being silently returned to the login page, they land on an explanation page ("You can't sign in right now") with the same wording |
| **Trying to register at a suspended institution** | *"This institution isn't accepting new accounts right now."* — it deliberately doesn't say "suspended" to a stranger |
| **Finding their school on the login page** | A suspended institution **stays in the picker** (shown as closed to sign-ups) so its students can find it and get the explanation, rather than the school vanishing |

**Set `SUPPORT_EMAIL`** (see [`DEPLOYMENT.md`](DEPLOYMENT.md)): it's shown as a mail link in that notice. Without it the notice links to the Contact
page instead — which shows the contact details in `frontend/src/lib/legal.ts`, so fill those in too. A locked-out person with nowhere to go is the
worst version of this.

Technically it's a `403` with `{"detail", "code", "support_email"}` (`code` is `institution_suspended` or `account_deactivated`), raised only for
someone who has proved who they are — a correct password or a valid session. The frontend logs someone out on **those codes only**: any other 403
(a wrong password on *Delete my account*, a student on an admin page) is an ordinary error. Password-reset emails are still not sent for suspended or
deactivated accounts (they'd only lead back to this message).

## Sign-up policy

`tenants.registration_mode`: `open` (anyone may join as student/innovator —
right for the sojip home tenant) or `invite_only` (admin creates accounts —
the default for new institutions, because a stranger who registers would see
classmates' Idea-phase canvases in the review queue).

## Sign-in throttling

Guessing passwords is limited by counters in Redis (`app/services/rate_limiter.py`).
Three independent limits, because they stop three different attacks:

| Limit (defaults) | Stops |
|---|---|
| 8 attempts / 15 min per **account + address** | one person guessing one account |
| 100 attempts / 15 min per **address** | one machine trying many accounts |
| 30 attempts / hour per **account, any address** | guesses spread across many addresses |

Password-reset requests are limited too (5/hour per account+address, 20/hour per address).
A blocked caller gets `429` with a `Retry-After` header and "Try again in N minutes",
and is refused **before** the password is checked — so nobody can learn whether a guess
was right while locked out.

Properties worth knowing (each has a test):
* Attempts are **counted first, atomically**, so 50 parallel guesses can't slip past a limit of 10.
* The account+address limit is deliberately per-address: an attacker **can't lock the real
  owner out** of their own account from somewhere else.
* Accounts that don't exist are throttled **identically**, so the limiter can't reveal who has one.
* A correct sign-in **gives its own attempt back** — a class sharing one school address
  isn't punished for logging in. It does not erase earlier failures.
* Redis keys hold a hash, never an email or address, and every key expires (even one that
  somehow lost its expiry heals itself).
* **If Redis is down the limiter fails open** and logs a warning — a Redis outage must not
  mean nobody can sign in. Watch for `rate limiter unavailable` in the logs.

**Behind a reverse proxy you must set `TRUSTED_PROXY_HOPS=1`.** Without it every user appears
to come from the proxy and they all share one limit (the API logs a warning at startup in
production). It reads the address the proxy appended to `X-Forwarded-For`; with it left at 0
that header is ignored, because anyone can send it.

**Unlocking someone** (there's no UI for this yet; they can also just wait out the window):

```bash
# everything:
docker compose exec redis sh -c "redis-cli --scan --pattern 'rl:login:*' | xargs -r redis-cli del"
```
Keys are hashed, so you clear a pattern rather than one account. Blocks are logged
(`sign-in blocked (tenant=… ip=… retry_after=…)`) but are **not** in the audit log —
an attacker could otherwise flood the database with rows.

## Audit log

Every administrative action is recorded, in the same transaction as the action
itself (so there is never a row for something that failed, nor an action
without a row): institution created / updated / suspended / reactivated, plan
changed, user added / role or status changed, password-reset link issued *and*
completed, sign-up policy changed. Requests that change nothing aren't events.

* **Operators** read it at `/platform/audit` (all institutions, or one).
* **Institution admins** see their own institution's history under "Recent
  activity" on `/admin/users` — including what SOJIP staff did, shown only as
  "SOJIP platform team" (an institution is entitled to know its plan changed,
  not which employee changed it).
* It stores *what changed* (a role, a plan, a policy: before → after), **never**
  a password, a reset link, a token, or anyone's work — a test asserts this on
  every code path that handles a secret.
* Append-only at the application level: no endpoint updates or deletes an
  event, and history survives the deletion of an institution or person
  (`tenant_id`/`actor_id` become null; the actor's email is kept as a snapshot).
  A database administrator can still alter rows — this guards against mistakes
  and casual tampering, not against them.

## Email

Password-reset emails are sent over SMTP (`app/services/email_service.py`). Every
provider offers SMTP, so nothing is tied to one vendor. Set these (see `.env.example`):

| Setting | Meaning |
|---|---|
| `SMTP_HOST`, `SMTP_PORT` | your provider's server (587 for STARTTLS, 465 for SSL) |
| `SMTP_SECURITY` | `starttls` (default) · `ssl` · `none` (a local mail catcher only) |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | credentials / API key |
| `SMTP_FROM` | e.g. `SOJIP <no-reply@sojip.com>` — **the domain must be verified with your provider** |
| `FRONTEND_URL` | public address; reset links are built from it (production refuses `localhost`) |

Typical provider hosts (confirm in your provider's docs): Resend `smtp.resend.com`,
Brevo `smtp-relay.brevo.com`, Postmark `smtp.postmarkapp.com`, Mailgun `smtp.mailgun.org`,
Amazon SES `email-smtp.<region>.amazonaws.com`. A personal Gmail/Workspace account works
for a trial (app password) but has low daily limits — use a transactional provider in production.

**Deliverability — do this or reset emails land in spam.** In your DNS, add the SPF and
DKIM records your provider gives you for the sending domain, and a DMARC record. Send a
test reset to a Gmail and an Outlook address and check the inbox *and* the spam folder.

Properties (each has a test):
* **TLS certificates are verified**, and STARTTLS is *required* when configured — if a server
  doesn't offer it the send fails; it never quietly falls back to plaintext. Credentials are
  never sent to a server whose certificate didn't verify, or over an unencrypted connection.
* **Sending never breaks the request.** A mail outage returns the same generic answer as
  always and is logged; the email goes out *after* the response, so a real account doesn't
  answer measurably slower than a missing one (which would reveal who has an account).
* **The token is committed before the email can go out**, so a link clicked instantly works.
* **No secrets in logs.** Outside development a failed or unconfigured send logs *that* it
  failed, never the message. (In development, with `SMTP_HOST` empty, the message — link
  included — is printed to the backend log so you can test without a mail server.)
* Recipients/subjects containing line breaks are refused; the HTML link is escaped; messages
  carry `Date` and `Message-ID`, and non-ASCII text is handled.

With `SMTP_HOST` unset in production the API starts but logs an **ERROR** at startup, and no
reset email is sent. The admin "reset link" buttons don't use email — they hand the link to
the admin — and remain the way to help someone whose email is wrong or unreachable.

## Before going live

Server setup, HTTPS, backups and restore are in [`DEPLOYMENT.md`](DEPLOYMENT.md). The checklist for the *application*:

- [ ] Choose real passwords: `PLATFORM_SEED_PASSWORD=… python -m app.utils.seed_platform`
      (the script refuses the dev default when `ENVIRONMENT=production`).
- [x] Migrations run automatically on every deploy (the `migrate` service).
- [ ] Postgres row-level security as defence in depth.
- [ ] Terms/Privacy pages: fill `frontend/src/lib/legal.ts`, get a lawyer's review, then `make legal-check` must pass.
- [x] Sign-in throttling (see above). **Set `TRUSTED_PROXY_HOPS=1` behind a proxy.**
- [x] An audit log of admin actions (see above). Still to add: failed sign-ins.
- [x] Email delivery (see above). Set `SMTP_*`, `FRONTEND_URL`, and the DNS records; test to Gmail *and* Outlook.
- [ ] Custom roles / fine-grained permissions are **phase 2** — today's four
      roles are checked in dozens of places, so do it as one deliberate change.
