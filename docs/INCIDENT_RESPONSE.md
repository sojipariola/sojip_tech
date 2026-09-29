# Incident response

For a suspected breach, an outage, or an account takeover. **Fill in the contacts before launch and confirm your legal notification
deadlines with your lawyer *now* — not during an incident.**

## Contacts (fill in)
| Role | Name | Phone | Email |
|---|---|---|---|
| Incident lead (you) | | | |
| Backup person | | | |
| Lawyer | | | |
| Hosting provider support | | | |
| Email provider support | | | |

## The first 15 minutes: contain first, investigate second
Write the time down. Then, whichever applies:

| Situation | Do this |
|---|---|
| One account is compromised | People → **Deactivate** (blocks their next request), then **Reset link**. |
| One institution is affected or hostile | Platform console → **Suspend** (immediate; all its sessions stop working). |
| Attacker may hold valid sessions | Change `SECRET_KEY` in `.env.production`, then `make prod-up`. **Every** sign-in becomes invalid; everyone must sign in again. |
| Database password leaked | `docker compose -f docker-compose.prod.yml exec postgres psql -U sojip_user -d sojip_db -c "ALTER USER sojip_user PASSWORD '<new>'"` **and** set the same in `.env.production`, then `make prod-up`. (Changing only the env file does *not* change an existing database's password.) |
| Stored GitHub tokens exposed (`TOKEN_ENCRYPTION_KEY` leaked) | Change the key (stored tokens become unreadable, so people must reconnect GitHub) **and** revoke the tokens on GitHub's side — check the OAuth App settings for revoking all user tokens. |
| Mail credentials exposed | Rotate them at your email provider, update `SMTP_PASSWORD`, `make prod-up`. |
| Under active attack / need the site dark | `docker compose -f docker-compose.prod.yml --env-file .env.production stop caddy` — cuts public access but keeps the database up. `make prod-down` stops everything. |

## Preserve evidence *before* you fix things
```bash
P="docker compose -f docker-compose.prod.yml --env-file .env.production"
$P logs --since 72h --no-color > incident-$(date +%F)-logs.txt   # rotated logs are short-lived; grab them now
make backup-now                                                    # a dated snapshot of the database as it is
```
The **audit log** (Platform → Activity, or `GET /api/v1/platform/audit`) shows who did what to accounts and institutions, with times.
It records administrative actions, not students' work. Don't delete or "tidy" anything until you've copied what you need.

## Work out the scope — write down the answers
1. **What** was exposed or changed? (accounts, emails, project content, GitHub tokens, backups)
2. **Whose?** Which institutions and how many people? Are any of them children?
3. **Since when, until when?** Use the logs and audit log.
4. **How** did it happen, and is it closed? (Don't announce "fixed" until you can show it.)

## Notify
* **Institutions first.** For their accounts they are usually the *controller* (see the Privacy Policy) and have their own duties and
  deadlines; they need to hear from you promptly and plainly.
* **Regulator / individuals.** Many regimes set a short deadline — often **72 hours** from becoming aware — for certain breaches, and
  require telling affected people when the risk is high. *Confirm yours with your lawyer in advance.* Deadline: __________.
* Say what happened, what data, what you've done, what people should do (change passwords, watch for phishing), and who to contact.
  Don't speculate, don't minimise, don't blame.

### Message template (edit, then have your lawyer check anything with legal weight)
> **Subject:** Security incident affecting your SOJIP account
> On [date] we discovered [what happened]. It involved [what information] for [who]. It did not involve [what was not affected].
> We have [what you did]. We recommend you [what they should do]. We are sorry. Contact [SUPPORT_EMAIL] with questions.
> We will update you by [date/time].

## Recover
* Restore from backup only if data was damaged — and **re-apply every erasure** dated after the backup from your erasure log
  ([why](PRIVACY_AND_DATA.md#-after-restoring-a-backup-re-apply-erasures)). See [`DEPLOYMENT.md`](DEPLOYMENT.md#restoring-disaster-recovery).
* Bring services back gradually; re-run `scripts/smoke-test.sh https://yourdomain`; watch the logs closely for a week.

## Afterwards (within a week)
Write a short blameless review: timeline, cause, what worked, what didn't, and 3 concrete changes — each with an owner and a date.
Update this page with anything that surprised you.
