"""
Integration tests for the Project Ideas library — platform-wide reference
content backed by compiled JSON (app/data/project_ideas.json), readable by any
signed-in user regardless of institution.
"""
import json
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

API = "/api/v1/project-ideas"
DATA = Path(__file__).resolve().parents[2] / "app" / "data" / "project_ideas.json"
IDEA_FIELDS = (
    "title", "category", "problem", "users", "stack", "scaffold",
    "tests", "mvp", "improvements", "deploy", "risk",
)


# ─── the data file itself ────────────────────────────────

def test_every_idea_is_complete_and_uniquely_addressable():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    ideas = data["ideas"]
    assert len(ideas) >= 200
    slugs = [i["slug"] for i in ideas]
    assert len(set(slugs)) == len(slugs), "two ideas share a slug"
    for idea in ideas:
        # Hyphenated like every other slug in the app, and safe in a URL.
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", idea["slug"]), idea["slug"]
        for field in IDEA_FIELDS:
            assert idea[field].strip(), f"{idea['slug']} has an empty {field}"
        assert idea["category"] in data["categories"], idea["slug"]
    for cat in data["categories"]:
        for level in ("domain", "beginner", "intermediate", "professional", "regs"):
            assert data["curriculum"][cat][level].strip(), f"{cat} curriculum lacks {level}"


# ─── the API ─────────────────────────────────────────────

async def test_project_ideas_require_sign_in(client):
    assert (await client.get(API)).status_code in (401, 403)
    assert (await client.get(f"{API}/medication-reminder-app")).status_code in (401, 403)


async def test_list_returns_categories_and_a_card_per_idea(auth_client):
    resp = await auth_client.get(API)
    assert resp.status_code == 200, resp.text
    body = resp.json()

    ideas = body["ideas"]
    assert len(ideas) >= 200
    assert {"slug", "num", "title", "category", "problem", "stack"} == set(ideas[0])
    assert "medication-reminder-app" in {i["slug"] for i in ideas}

    categories = {c["id"]: c for c in body["categories"]}
    assert categories["health"]["label"] == "Health & Medicine"
    # Category counts add up to the catalogue, and none is empty.
    assert sum(c["count"] for c in categories.values()) == len(ideas)
    assert all(c["count"] > 0 for c in categories.values())


async def test_students_can_read_them_too(student_client):
    resp = await student_client.get(API)
    assert resp.status_code == 200, resp.text


async def test_detail_has_the_full_brief_and_its_learning_path(auth_client):
    resp = await auth_client.get(f"{API}/medication-reminder-app")
    assert resp.status_code == 200, resp.text
    idea = resp.json()
    assert idea["title"] == "Medication Reminder App"
    assert idea["category_label"] == "Health & Medicine"
    for field in IDEA_FIELDS:
        assert idea[field]
    assert set(idea["curriculum"]) == {"domain", "beginner", "intermediate", "professional", "regs"}

    # Neighbours come from the same category and never include the idea itself.
    assert 0 < len(idea["related"]) <= 6
    assert all(r["slug"] != "medication-reminder-app" for r in idea["related"])
    for r in idea["related"]:
        other = (await auth_client.get(f"{API}/{r['slug']}")).json()
        assert other["category"] == idea["category"]


async def test_unknown_idea_is_a_404(auth_client):
    resp = await auth_client.get(f"{API}/no-such-idea")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Project idea not found"
