# Privacy, data rights & the legal pages

> **This is not legal advice, and neither are the Terms/Privacy pages.** They were drafted from what the
> software actually does, and every claim in them was checked against the code and database. They have
> **not** been reviewed by a lawyer. SOJIP holds data about children, so get them reviewed before launch.

## Finishing the legal pages

1. Fill every value in `frontend/src/lib/legal.ts` (company name, address, contact and privacy emails, governing
   law, regulator, hosting and email providers, payment terms, liability wording). Until you do, every legal
   page shows a yellow **Draft** banner saying how many placeholders remain.
2. Have a lawyer review both documents; then set `reviewedByCounsel: true`.
3. Run **`make legal-check`** before launch. It fails — and lists what's left — while anything is still a draft.
   (CI runs the non-strict `npm run check:legal` on every push; it proves the pages behave correctly and that no
   `[PLACEHOLDER]` can hide in page text outside the config.)
4. If you change either document in a way people should re-accept, bump **both** `TERMS_VERSION`
   (`backend/app/legal.py`) and `effectiveDate` (`legal.ts`). A test fails if they differ.

### Questions to put to your lawyer
(I'm listing questions, not answers — the answers depend on where you and your users are.)
* Are you the **controller** for individual sign-ups and a **processor** for institution accounts, as the policy
  says? Do you need a data-processing agreement with each institution?
* What **lawful basis** covers each purpose? Is any consent needed beyond the sign-up checkbox?
* **Children**: what parental-consent and age rules apply in the countries you'll serve (the policy currently says
  16+ to sign up alone, otherwise via a school)? Any children's-privacy design codes?
* **International transfers** — where the server, your email provider and any support staff are.
* Do you need to **register** with a data-protection authority or name a representative?
* **Liability**, warranty and governing-law wording; payment/refund terms before you charge anyone.
* A **breach-notification** procedure (the policy promises notification "as the law requires").

## Changing an email address (why it isn't instant)

The email is both the sign-in and where reset links go, so changing it must not be a shortcut to taking over an account.
* You re-enter your **password** (wrong guesses are throttled).
* A single-use **confirmation link goes to the NEW address** (1 hour). Nothing changes until it's followed — so a typo
  can't lock anyone out, and it proves control of the new mailbox. The page asks for a **click** rather than confirming
  on load, so an email scanner that opens links can't burn the token.
* Asking for an address that's taken (or your own) gets **the same reply** as a free one, and sends nothing, so the form
  can't be used to find out who has an account. The address is checked again when the link is followed.
* On confirmation **every outstanding password-reset and email-change link is cancelled** (so nothing already sitting in
  the old mailbox works), and the **old address is told** the account moved (new address shown masked).
* An admin correcting an email skips the link (admins can already issue reset links) but cancels outstanding reset links too.
* The audit log records *that* a name/email changed and never the values.

## What is stored, who sees it, and when it goes

| Data | Where | Who can see it | Removed when |
|---|---|---|---|
| Name, email, role, tier, institution | `users` | the person; their institution's admins/teachers; SOJIP operators (account metadata) | account deleted |
| Password | `users` (bcrypt hash only) | nobody — never returned or exported | account deleted |
| Terms acceptance (version + time) | `users` | operators | account deleted |
| Projects, canvases, plans, diagrams | `projects`, `artifacts` | the owner; their institution's teachers/admins. Classmates see **only the Idea canvas**, only in the review queue | account or institution deleted |
| Peer reviews, teacher feedback | `peer_validations`, `remarks` | as above | author *or* project deleted (see below) |
| Game scores | `game_scores` | owner, staff | account deleted |
| Profile picture | file in `media/avatars` | anyone with the URL (it's a public path) | account deleted (file removed) |
| GitHub username + token (optional) | `users` (token encrypted) | server only | disconnect, or account deleted — and GitHub is asked to revoke |
| Audit log of admin actions | `audit_events` | operators; the institution's admins | never deleted, but a person's **identity is redacted** on erasure |
| Sign-in throttling counters | Redis, hashed | nobody | expire within ≤1 hour |
| Server logs | Docker json-file logs | operators | rotate (5 × 10 MB per service) |
| Database backups | `./backups` | operators | `BACKUP_KEEP_DAYS` (14) |

No cookies. One `localStorage` item (the sign-in token). No analytics, ads or third-party scripts.
AI features run on the operator's own Ollama, so submitted text is not sent to an outside AI company
(**if you ever switch to a hosted AI API, the Privacy Policy must change**).

## How each right is fulfilled

| Right | How |
|---|---|
| **Access / portability** | Profile → *Download my data* (`GET /users/me/export`): a JSON file of the person's account, projects and contents, feedback and reviews (others shown as "a classmate"/"your teacher", never named), scores and account activity. Excludes the password hash and GitHub token. Limited to 5/hour; each export is recorded. |
| **Erasure** | Profile → *Delete my account* (`DELETE /users/me`; re-enter password + type DELETE). An institution admin can erase someone (People → Delete…, typing their email). The platform can close an institution (must be **suspended first**; type its code). |
| **Withdraw GitHub consent** | Settings → GitHub → Disconnect: clears the stored token **and** asks GitHub to revoke it; says plainly if GitHub didn't confirm. |
| **Rectification** | Profile → *Account details*: edit your name (`PATCH /users/me`) and change your email (`POST /users/me/email-change`, see below). An institution admin can correct anyone's name/email (People → Edit…). |
| **Object / restrict** | Handle by email to the privacy contact; an admin can *deactivate* an account (reversible) as a restriction. |

### What erasing a person does
Removes their account, projects and everything in them, scores, reset tokens, **the peer reviews they wrote** and **the
feedback they authored**; removes their avatar file; asks GitHub to revoke their token; redacts their name/email from the
audit log everywhere it appears (actor, target, details) while keeping the fact that events happened; and records a
`user.deleted` event containing no personal data.

Consequences to be aware of (they're stated in the delete dialog):
* **Reviews other people relied on disappear** — a peer review counts toward a classmate's idea gate, so deleting a
  reviewer can lower a classmate's count. A teacher's deleted feedback disappears from students' projects.
* **Institution content stays**: teacher notes, resources and deployments keep existing with the author link cleared.
* Guards: the only active admin of an institution and platform admins can't be erased (that would lock the
  institution or the console out); everything else needs the typed confirmation.

### What it cannot do
* **Backups** keep deleted data until they expire (14 days). The Privacy Policy says so.
* **Third parties**: repositories/files someone pushed to *their own* GitHub, and email logs at your email provider, are
  outside SOJIP and untouched.

## ⚠ After restoring a backup, re-apply erasures

A disaster-recovery restore (see `DEPLOYMENT.md`) puts the database back **as it was when the backup was taken**. Anyone
erased *since* then **reappears** — including the record that they were erased, because that lives in the same database.

So keep an **erasure log outside the database** (a spreadsheet or your ticket system: date, who, institution, who
requested it), and after **any** restore re-run every erasure dated after the backup. This is a real compliance
obligation, not a nicety.

## Handling a request from a school or a parent
1. Establish who is the controller: for an institution account, the **institution** (send the request to them; they can
   use *People → Delete…* or ask you). For an individual sign-up, you are.
2. Verify the requester (a request arriving from the account's own address, or from the institution's admin).
3. Access → ask the person to use *Download my data*, or send it yourself from their session with their consent.
   Erasure → an institution admin deletes; if the institution is gone or unresponsive, only the **platform admin** can act,
   and there is no cross-institution per-person delete by design.
4. Log the erasure (see above), then reply. Deletion is immediate; backups clear within 14 days.

## Known gaps — decide before or shortly after launch
* **No content-access audit for SOJIP staff.** Operators' *tools* show no project content, but someone with database
  access could read it, unrecorded. The Privacy Policy is worded to say exactly that; building an explicit, audited
  "support access" action would let you say more.
* **Terms acceptance** is recorded only for self-registration. Accounts created by an admin have no recorded acceptance
  (the institution is responsible), and there is **no re-acceptance flow** when the terms change.
* **GitHub permissions are broad** (`repo workflow user:email`). Narrower scopes would reduce risk if the token leaked.
* **Institution-created accounts** rely on the institution having obtained any needed parental permission; SOJIP doesn't
  verify age or collect date of birth (deliberate data minimisation).
* Avatars are served from a **public path** to anyone who has the URL (the URL is the user's id, which isn't secret).
