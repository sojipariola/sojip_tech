"""
Concept explanation pages.

This is platform-wide reference curriculum content, not tenant data —
any authenticated user can read it, regardless of which institution
they belong to, and nothing here is ever written to. Backed by a
compiled JSON file rather than a database table: there's nothing here
that changes at runtime, so there's nothing a table would buy us.
"""
import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.dependencies import get_current_user
from app.models.user import User

router = APIRouter()

DATA_PATH = Path(__file__).resolve().parent.parent.parent.parent / "data" / "concepts.json"


@lru_cache(maxsize=1)
def _load_concepts() -> list[dict]:
    return json.loads(DATA_PATH.read_text())


@router.get("")
async def list_concepts(user: User = Depends(get_current_user)):
    """Lightweight list — enough for the Resource Library to link cards to a slug."""
    return [
        {
            "slug": c["slug"],
            "title": c["title"],
            "language": c["language"],
            "category": c["category"],
            "tagline": c["tagline"],
        }
        for c in _load_concepts()
    ]


@router.get("/{slug}")
async def get_concept(slug: str, user: User = Depends(get_current_user)):
    """Full explanation page: overview, objectives, core concepts, session notes."""
    for c in _load_concepts():
        if c["slug"] == slug:
            return c
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concept not found")
