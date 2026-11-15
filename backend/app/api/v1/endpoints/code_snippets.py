"""
Code snippets library — real, working code grouped by topic, meant to
be copied, modified, and used directly (unlike a Teacher Note's
prose). Platform-wide reference content, same reasoning as
app.api.v1.endpoints.concepts: any authenticated user can read it,
nothing here is ever written to, backed by a compiled JSON file
rather than a table.
"""
import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.dependencies import get_current_user
from app.models.user import User

router = APIRouter()

DATA_PATH = Path(__file__).resolve().parent.parent.parent.parent / "data" / "code_snippets.json"


@lru_cache(maxsize=1)
def _load_groups() -> list[dict]:
    return json.loads(DATA_PATH.read_text())


@router.get("")
async def list_snippet_groups(user: User = Depends(get_current_user)):
    """Lightweight list — one entry per topic, with a snippet count."""
    return [
        {
            "slug": g["slug"],
            "title": g["title"],
            "language": g["language"],
            "category": g["category"],
            "snippet_count": len(g["snippets"]) + (1 if g["project_solution"] else 0),
        }
        for g in _load_groups()
    ]


@router.get("/{slug}")
async def get_snippet_group(slug: str, user: User = Depends(get_current_user)):
    """Full group: every session snippet plus the project solution, ready to copy."""
    for g in _load_groups():
        if g["slug"] == slug:
            return g
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snippet group not found")
