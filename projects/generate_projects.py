#!/usr/bin/env python3
"""
generate_projects.py
Reads projects.json (schema_version 3.0, 220 projects) and writes one folder
per project containing a rich, self-contained read_plan.txt written for
beginners, intermediates, and professionals.

Usage:
    python generate_projects.py
    python generate_projects.py --data projects.json --out projects
    python generate_projects.py --only 1-10
    python generate_projects.py --only 81,82,90,131-140
    python generate_projects.py --overwrite
    python generate_projects.py --with-json     # also write project.json per folder

Stdlib only. Idempotent by default (won't overwrite existing read_plan.txt
unless --overwrite is passed).
"""

import argparse
import json
import os
import re
import sys
import textwrap
from datetime import datetime

# ---------------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------------

WIDTH = 92
RULE = "=" * WIDTH
SUBRULE = "-" * WIDTH

# Canonical section order for every read_plan.txt
SECTIONS = [
    "1. OVERVIEW",
    "2. PROBLEM STATEMENT",
    "3. TARGET USERS & PERSONAS",
    "4. RECOMMENDED TECHNOLOGY STACK",
    "5. SCAFFOLDING (FOLDER STRUCTURE)",
    "6. LEARNING PATH — BEGINNER",
    "7. LEARNING PATH — INTERMEDIATE",
    "8. LEARNING PATH — PROFESSIONAL",
    "9. TESTING STAGES",
    "10. MVP (MINIMUM VIABLE PRODUCT)",
    "11. RISKS, ETHICS & REGULATORY NOTES",
    "12. IMPROVEMENTS / ROADMAP",
    "13. DEPLOYMENT",
    "14. DOMAIN REFERENCE (REGS & SPECIAL NOTES)",
    "15. FIRST-WEEK PLAN (DAY 1–5)",
    "16. DEFINITION OF DONE",
]

# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def slugify(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")
    return s[:64] or "project"

def wrap(text: str, indent: int = 0) -> str:
    if not text:
        return ""
    return textwrap.fill(
        text,
        width=WIDTH,
        initial_indent=" " * indent,
        subsequent_indent=" " * indent,
        break_long_words=False,
        break_on_hyphens=False,
    )

def bullets(items, indent: int = 2) -> str:
    return "\n".join(wrap(f"- {i}", indent=indent) for i in items if i)

def numbered(items) -> str:
    return "\n".join(wrap(f"{n}. {i}", indent=2) for n, i in enumerate(items, 1) if i)

def section(title: str, body: str) -> str:
    if body is None:
        body = "(not specified)"
    return f"{SUBRULE}\n{title}\n{SUBRULE}\n{body}\n"

def parse_only(spec: str):
    if not spec:
        return None
    nums = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            nums.update(range(int(a), int(b) + 1))
        else:
            nums.add(int(part))
    return nums

# ---------------------------------------------------------------------------
# PLAN BUILDER
# ---------------------------------------------------------------------------

def build_plan(project: dict, curriculum: dict, category_labels: dict,
               schema_version: str, generated_at: str) -> str:
    num = project["num"]
    title = project["title"]
    cat = project.get("category", "")
    cat_label = category_labels.get(cat, cat)
    cur = curriculum.get(cat, {})

    lines = []

    # ---- Header block ----
    lines.append(RULE)
    lines.append(f"PROJECT {num:03d}: {title}")
    lines.append(RULE)
    lines.append(f"Category      : {cat_label} ({cat})")
    lines.append(f"Domain        : {cur.get('domain', 'n/a')}")
    lines.append(f"Schema        : {schema_version}")
    lines.append(f"Generated     : {generated_at}")
    lines.append(f"Slug          : {project.get('slug') or slugify(title)}")
    lines.append("")

    # ---- 1. Overview ----
    overview = (
        f"{title} is a {cat_label.lower()} project. This plan is written for three audiences: "
        f"beginners who will build the smallest working version, intermediates who will harden it "
        f"for real users, and professionals who will take it to production with proper safety, "
        f"compliance, and operations."
    )
    lines.append(section(SECTIONS[0], wrap(overview)))

    # ---- 2. Problem ----
    problem = project.get("problem", "")
    framing = (
        "Before writing any code, restate the problem in one sentence:\n"
        "  <who> struggles with <what> because <why>, causing <measurable cost>.\n\n"
        "If you cannot fill in '<measurable cost>', interview 5 users before continuing."
    )
    lines.append(section(SECTIONS[1], wrap(problem) + "\n\n" + wrap(framing)))

    # ---- 3. Users ----
    users = project.get("users", "")
    personas = (
        "Identify 2–3 primary personas (end user, operator/admin, and any regulator or partner). "
        "For each: one-line goal, one-line pain, the moment in the day they would use this. "
        "Recruit at least 5 real users for interviews before building."
    )
    lines.append(section(SECTIONS[2], wrap(users) + "\n\n" + wrap(personas)))

    # ---- 4. Stack ----
    stack = project.get("stack", "")
    stack_notes = (
        "Suggested stack is a starting point, not a mandate. Prefer boring, well-documented "
        "tools you already know. Deviate only with a written reason in docs/adr/."
    )
    lines.append(section(SECTIONS[3], wrap(stack) + "\n\n" + wrap(stack_notes)))

    # ---- 5. Scaffolding ----
    scaffold = project.get("scaffold", "")
    scaffold_tree = textwrap.dedent(f"""\
        {slugify(title)}/
        ├── README.md                # one-paragraph pitch + how to run
        ├── docs/                    # architecture, decisions, user research, threat model
        │   ├── adr/                 # architecture decision records (0001-*.md)
        │   ├── user-research.md
        │   └── threat-model.md
        ├── {scaffold.replace(', ', chr(10) + '        ')}
        ├── tests/                   # unit / integration / e2e / load
        ├── scripts/                 # dev + ops helpers (seed, backup, restore-drill)
        ├── infra/                   # docker-compose, migrations, IaC
        └── .github/workflows/       # CI (lint, test, build, deploy)
    """)
    scaffold_body = (
        "Project-specific scaffold (from projects.json):\n"
        + wrap(scaffold)
        + "\n\nA conventional monorepo layout:\n\n"
        + scaffold_tree
    )
    lines.append(section(SECTIONS[4], scaffold_body))

    # ---- 6–8. Learning paths ----
    beginner = cur.get("beginner", "Pick one narrow use case and build the smallest vertical slice.")
    intermediate = cur.get("intermediate", "Add auth, tests, logging, and a staging environment.")
    professional = cur.get("professional", "Add monitoring, security review, and a pilot with real users.")

    beginner_check = bullets([
        "Repo + README + a runnable 'hello world' for each major component.",
        "User story and acceptance criteria for the MVP written down before coding.",
        "One thin vertical slice implemented end-to-end (UI → API → DB → back to UI).",
        "3–5 unit tests for the slice; CI runs them on every push.",
        "Demo to one real user; log what confused them in docs/user-research.md.",
    ])
    lines.append(section(SECTIONS[5], wrap(beginner) + "\n\nBeginner checklist:\n" + beginner_check))

    intermediate_check = bullets([
        "Authentication, authorization, and role separation.",
        "Structured logging, error tracking (Sentry or equivalent), basic metrics.",
        "Integration tests for the API + DB boundary.",
        "Threat model (STRIDE) for the MVP; fix the top 3 findings.",
        "Staging environment separate from production.",
        "User guide and a data-retention policy drafted.",
    ])
    lines.append(section(SECTIONS[6], wrap(intermediate) + "\n\nIntermediate checklist:\n" + intermediate_check))

    professional_check = bullets([
        "Architecture decision record (ADR) for every major choice.",
        "Threat model reviewed by a second engineer; mitigations tracked.",
        "Observability: SLIs/SLOs, dashboards, alerting with runbooks.",
        "Security: dependency scanning, secrets management, SBOM, code review.",
        "Accessibility audit (WCAG 2.2 AA) if the UI serves the public.",
        "Data protection: PII inventory, retention schedule, backup + restore drill.",
        "Field pilot with a partner org; evaluation plan and outcome metrics.",
        "Handover plan: who operates it, how it's funded, how it's updated.",
    ])
    lines.append(section(SECTIONS[7], wrap(professional) + "\n\nProfessional checklist:\n" + professional_check))

    # ---- 9. Testing stages ----
    tests = project.get("tests", "")
    stage_table = textwrap.dedent("""\
        Layer          What it covers                                              Tools
        -------------  ----------------------------------------------------------  -------------------------------------
        Unit           One function/component in isolation. Fast, no network.      pytest / vitest / Jest / Flutter test
        Integration    Components together (API + DB, client + mocked API).        pytest + Testcontainers / supertest
        Contract       API schemas match between client and server.                 OpenAPI + Schemathesis / Pact
        End-to-end     Full critical path on real (or emulated) device/browser.     Playwright / Flutter integration_test
        Performance    Latency + throughput under realistic load.                   k6 / Locust / JMeter
        Security       Automated scanning + manual review of top risks.             OWASP ZAP / bandit / semgrep
        Accessibility  Keyboard nav, contrast, screen-reader labels.                axe-core / Lighthouse / NVDA
        Usability      Watch 5 real users attempt the core task.                    Moderated think-aloud sessions
        Field/Pilot    Real environment, real users, defined period.                Pilot agreement + eval plan
        Regression     Re-run critical tests on every change + before release.      CI pipeline
    """)
    dod_tests = (
        "Definition of Done for MVP: unit + integration + one E2E for the critical path pass in CI; "
        "one short usability session completed; known risks documented in docs/threat-model.md."
    )
    lines.append(section(
        SECTIONS[8],
        "Project-specific tests (from projects.json):\n" + wrap(tests)
        + "\n\nStandard testing layers:\n\n" + stage_table + "\n" + wrap(dod_tests),
    ))

    # ---- 10. MVP ----
    mvp = project.get("mvp", "")
    mvp_rules = bullets([
        "One persona, one core job, one path. No settings, no extra roles in v0.1.",
        "Every screen answers: what can the user do here, and what happens next?",
        "Ship to 5 real users before expanding scope. Log what they did not understand.",
        "Write an explicit 'not in MVP' list to resist scope creep.",
    ])
    lines.append(section(SECTIONS[9], wrap(mvp) + "\n\nMVP rules:\n" + mvp_rules))

    # ---- 11. Risks ----
    risk = project.get("risk", "")
    regs = cur.get("regs", "")
    special = cur.get("special", "")
    risk_body = [wrap(f"Primary risk (from projects.json): {risk}")]
    if regs:
        risk_body.append(wrap(f"Regulatory context: {regs}"))
    if special:
        risk_body.append(wrap(f"Category rule: {special}"))
    risk_body.append(wrap(
        "Baseline every project should meet: minimize data collected, encrypt at rest and in "
        "transit, log access to sensitive data, write an incident-response plan, and get review "
        "from someone who is not you."
    ))
    lines.append(section(SECTIONS[10], "\n\n".join(risk_body)))

    # ---- 12. Improvements ----
    improvements = project.get("improvements", "")
    roadmap = bullets([
        "Deepen the core job (better advice, better matching, better dashboards) before adding new jobs.",
        "Localization and accessibility — often highest-impact for real users.",
        "Offline-first / low-bandwidth modes if users are not always connected.",
        "Integrations (SMS gateways, existing systems of record, open data sources).",
        "Analytics with privacy safeguards to guide the next iteration.",
        "Operational maturity: monitoring, alerting, backups, restore drills.",
        "A formal evaluation (controlled pilot) with published methodology and outcomes.",
    ])
    lines.append(section(SECTIONS[11], wrap(improvements) + "\n\nOrder of leverage:\n" + roadmap))

    # ---- 13. Deployment ----
    deploy = project.get("deploy", "")
    deploy_steps = bullets([
        "Containerize the backend (Dockerfile) and define docker-compose for local dev.",
        "CI: lint + unit + integration on every push; build artifacts on tags.",
        "Staging: deploy on every merge to main; smoke-test automatically; manual QA on critical path.",
        "Production: deploy by tag; use a hosting provider suited to the stack.",
        "Secrets: platform secret manager (never commit). Rotate on a schedule.",
        "Observability: structured logs, error tracking (Sentry), uptime checks, dashboards.",
        "Backups: automated daily, encrypted, and tested with a restore drill before pilot.",
        "Rollback: keep the previous release deployable; document exact rollback steps in docs/.",
        "For field/IoT: OTA update channel, device identity, and a way to recover a bricked device.",
    ])
    lines.append(section(
        SECTIONS[12],
        wrap(deploy) + "\n\nStandard deployment path:\n" + deploy_steps
        + "\n\n"
        + wrap("Before any real-user pilot: threat model reviewed, backup restored successfully, "
               "incident contact published, and a data-retention policy written."),
    ))

    # ---- 14. Domain reference ----
    domain_parts = []
    if regs:
        domain_parts.append(wrap(f"Regulations: {regs}"))
    if special:
        domain_parts.append(wrap(f"Special note: {special}"))
    if not domain_parts:
        domain_parts.append(wrap("No domain-specific regulations captured in projects.json."))
    lines.append(section(SECTIONS[13], "\n\n".join(domain_parts)))

    # ---- 15. First-week plan ----
    first_week = numbered([
        "Create repo, README, folder skeleton from section 5, and CI that runs a single passing test.",
        "Interview 2–3 target users; write the problem statement and one-sentence MVP in docs/user-research.md.",
        "Build the thinnest vertical slice (UI → API → DB → back). Demo it end-to-end.",
        "Add 3–5 unit tests and 1 integration test; wire them into CI.",
        "Draft the threat model and the 'not in MVP' list. Show the slice to one real user and log feedback.",
    ])
    lines.append(section(SECTIONS[14], first_week))

    # ---- 16. DoD ----
    dod = bullets([
        "MVP demonstrated to at least 5 real users from the target group.",
        "Critical path covered by unit + integration + one E2E test in CI.",
        "Threat model reviewed; top risks mitigated or documented.",
        "Backup restored successfully at least once.",
        "Incident contact + data-retention policy published.",
        "Known limitations documented in README and docs/.",
    ])
    lines.append(section(SECTIONS[15], dod))

    lines.append(RULE)
    lines.append("END OF PLAN")
    lines.append(RULE)
    return "\n".join(lines) + "\n"

# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="Generate project folders + read_plan.txt from projects.json")
    ap.add_argument("--data", default="projects.json", help="path to projects.json (default: ./projects.json)")
    ap.add_argument("--out", default="projects", help="output directory (default: ./projects)")
    ap.add_argument("--overwrite", action="store_true", help="overwrite existing read_plan.txt")
    ap.add_argument("--only", default=None, help="subset, e.g. '1-10' or '81,82,131-140'")
    ap.add_argument("--with-json", action="store_true", help="also write project.json per folder")
    args = ap.parse_args()

    if not os.path.exists(args.data):
        sys.exit(f"error: {args.data} not found. Pass --data path/to/projects.json")

    with open(args.data, encoding="utf-8") as f:
        data = json.load(f)

    projects = data.get("projects", [])
    curriculum = data.get("curriculum", {})
    categories = data.get("categories", {})
    schema_version = data.get("schema_version", "unknown")
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    if not projects:
        sys.exit(f"error: no projects found in {args.data}")

    # Warn about categories that have no curriculum entry
    missing_curr = sorted({p["category"] for p in projects if p["category"] not in curriculum})
    if missing_curr:
        print(f"warn: no curriculum entry for categories: {missing_curr} "
              f"(those plans will use generic beginner/intermediate/professional guidance)")

    # Warn about categories with no label
    missing_labels = sorted({p["category"] for p in projects if p["category"] not in categories})
    if missing_labels:
        print(f"warn: no human-readable label for categories: {missing_labels}")

    only = parse_only(args.only)
    os.makedirs(args.out, exist_ok=True)

    created = skipped = 0
    for p in projects:
        if only is not None and p["num"] not in only:
            continue
        folder_name = f"{p['num']:03d}_{p.get('slug') or slugify(p['title'])}"
        folder = os.path.join(args.out, folder_name)
        os.makedirs(folder, exist_ok=True)

        plan_path = os.path.join(folder, "read_plan.txt")
        if os.path.exists(plan_path) and not args.overwrite:
            skipped += 1
        else:
            with open(plan_path, "w", encoding="utf-8") as f:
                f.write(build_plan(p, curriculum, categories, schema_version, generated_at))
            created += 1

        if args.with_json:
            with open(os.path.join(folder, "project.json"), "w", encoding="utf-8") as f:
                json.dump(p, f, indent=2, ensure_ascii=False)

        print(f"  {'skip' if skipped and not created else 'make'} {folder}")

    print(f"\nDone. created={created}, skipped={skipped}, out={os.path.abspath(args.out)}")

if __name__ == "__main__":
    sys.exit(main())