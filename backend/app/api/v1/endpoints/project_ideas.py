"""
Project ideas — a catalogue of real-world problems a student could take on.

Platform-wide reference content, like the Concept and Code libraries: any
signed-in user can read it, whatever their institution, and nothing here is
ever written to. Backed by a compiled JSON file (app/data/project_ideas.json)
that is generated from projects/projects.json by projects/build_app_data.py
— edit the source and rebuild, never this file's data by hand.

An idea is a STARTING POINT, not a project: it describes a problem, who has
it and one sensible way to build an answer. The student still does the work
of every phase themselves.
"""
import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.dependencies import get_current_user
from app.models.user import User

router = APIRouter()

DATA_PATH = Path(__file__).resolve().parent.parent.parent.parent / "data" / "project_ideas.json"

RELATED_LIMIT = 6


@lru_cache(maxsize=1)
def _load() -> dict:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _by_slug() -> dict[str, dict]:
    return {idea["slug"]: idea for idea in _load()["ideas"]}


@router.get("")
async def list_project_ideas(user: User = Depends(get_current_user)):
    """Everything the gallery needs in one request: the categories (with how
    many ideas each holds) and a short card for every idea. The whole
    catalogue is a few hundred entries, so searching and filtering happen in
    the browser."""
    data = _load()
    counts: dict[str, int] = {}
    for idea in data["ideas"]:
        counts[idea["category"]] = counts.get(idea["category"], 0) + 1
    return {
        "categories": [
            {"id": cat, "label": label, "count": counts.get(cat, 0)}
            for cat, label in data["categories"].items()
        ],
        "ideas": [
            {
                "slug": i["slug"],
                "num": i["num"],
                "title": i["title"],
                "category": i["category"],
                "problem": i["problem"],
                "stack": i["stack"],
            }
            for i in data["ideas"]
        ],
    }


@router.get("/{slug}")
async def get_project_idea(slug: str, user: User = Depends(get_current_user)):
    """One idea in full, with its category's learning path and a few
    neighbouring ideas from the same category."""
    idea = _by_slug().get(slug)
    if idea is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project idea not found")
    data = _load()
    category = idea["category"]
    related = [
        {"slug": i["slug"], "title": i["title"]}
        for i in data["ideas"]
        if i["category"] == category and i["slug"] != slug
    ][:RELATED_LIMIT]
    return {
        **idea,
        "category_label": data["categories"][category],
        "curriculum": data["curriculum"][category],
        "related": related,
    }
