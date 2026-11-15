#!/usr/bin/env python3
"""
Turn projects.json (the authoring file, next to this script) into the data
file the SOJIP app serves on its "Project ideas" pages:

    backend/app/data/project_ideas.json

    python3 projects/build_app_data.py          # or:  make project-ideas

projects.json stays the place you EDIT. Run this afterwards; the backend
reads only the generated file (it is inside the backend image, projects/ is
not). Stdlib only.

What it changes on the way through:
  * slugs become hyphenated (medication-reminder-app), like every other slug
    in the app;
  * anything missing a required field, or a duplicate slug, stops the build
    with a message instead of producing a page with holes in it.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "projects.json"
TARGET = HERE.parent / "backend" / "app" / "data" / "project_ideas.json"

IDEA_FIELDS = (
    "title", "category", "problem", "users", "stack", "scaffold",
    "tests", "mvp", "improvements", "deploy", "risk",
)
CURRICULUM_FIELDS = ("domain", "beginner", "intermediate", "professional", "regs")


def slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:80]


def build(source: dict) -> dict:
    categories = source["categories"]
    curriculum = source["curriculum"]
    problems: list[str] = []
    ideas, seen = [], set()

    for cat in categories:
        missing = [f for f in CURRICULUM_FIELDS if not str(curriculum.get(cat, {}).get(f, "")).strip()]
        if missing:
            problems.append(f"category '{cat}': curriculum is missing {', '.join(missing)}")

    for p in source["projects"]:
        label = f"#{p.get('num', '?')} {p.get('title', '(no title)')}"
        missing = [f for f in IDEA_FIELDS if not str(p.get(f, "")).strip()]
        if missing:
            problems.append(f"{label}: missing {', '.join(missing)}")
            continue
        if p["category"] not in categories:
            problems.append(f"{label}: unknown category '{p['category']}'")
            continue
        slug = slugify(p["title"])
        if not slug or slug in seen:
            problems.append(f"{label}: slug '{slug}' is empty or already used")
            continue
        seen.add(slug)
        ideas.append({"num": p["num"], "slug": slug, **{f: p[f].strip() for f in IDEA_FIELDS}})

    if problems:
        raise SystemExit("projects.json has problems:\n  - " + "\n  - ".join(problems))

    ideas.sort(key=lambda i: i["num"])
    return {
        "schema_version": source.get("schema_version"),
        "categories": categories,
        "curriculum": {c: {f: curriculum[c][f].strip() for f in CURRICULUM_FIELDS} for c in categories},
        "ideas": ideas,
    }


def main() -> int:
    data = build(json.loads(SOURCE.read_text(encoding="utf-8")))
    TARGET.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {len(data['ideas'])} ideas in {len(data['categories'])} categories to {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
