"""
The AI Mentor's verdict on a *complete* Lean Canvas.

Two callers need the same answer:

  * the advisory "Ask AI Mentor" check (gates.py), and
  * real phase advancement (phase_advance.py), where the verdict can
    block the move.

The model takes up to ~2 minutes, and advancement must not hold a
request open that long or let a background worker change a project's
phase. So the slow part (asking the model) is separated from the fast,
authoritative part (deciding and moving the phase):

  1. A worker asks the model and stores the verdict here, keyed by the
     exact canvas text it judged.
  2. The request that actually advances the phase only *reads* that
     verdict. If there isn't one for the canvas as it stands right now,
     it hands off to a worker instead of waiting.

Keying on a hash of the canvas text means an edit after the check can
never ride on a stale approval: a changed canvas simply has no verdict
yet. Verdicts live in Redis with a TTL — they are cache, not records
(the record of an attempt is the GateEvaluation row advancement writes).

An AI outage is stored too, but only briefly: long enough for the
"check, then advance" hand-off to complete, short enough that the next
attempt after the model is back asks it for real.
"""
import hashlib
import json
import logging
from pathlib import Path
from uuid import UUID

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import settings

logger = logging.getLogger(__name__)

TTL_VERDICT_SECONDS = 3600
TTL_OUTAGE_SECONDS = 120

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "idea_gate.txt"


def build_message(canvas: dict) -> str:
    return (
        "Lean Canvas submitted by the student:\n\n"
        f"Problem: {canvas.get('problem', '')}\n"
        f"Solution: {canvas.get('solution', '')}\n"
        f"Unique Value: {canvas.get('unique_value', '')}\n"
        f"Unfair Advantage: {canvas.get('unfair_advantage', '')}\n"
    )


def _key(project_id: UUID, canvas: dict) -> str:
    digest = hashlib.sha256(build_message(canvas).encode("utf-8")).hexdigest()[:32]
    return f"idea_verdict:{project_id}:{digest}"


def _client() -> Redis:
    # Created per call, like the rate limiter: a shared client would be
    # bound to whichever event loop first used it, and this is called
    # from both request handlers and worker tasks.
    return Redis.from_url(
        settings.redis_url, socket_connect_timeout=1, socket_timeout=1, decode_responses=True
    )


async def cached_verdict(project_id: UUID, canvas: dict) -> dict | None:
    """The stored verdict for exactly this canvas, or None. Never raises."""
    try:
        client = _client()
        try:
            raw = await client.get(_key(project_id, canvas))
        finally:
            await client.aclose()
        return json.loads(raw) if raw else None
    except (RedisError, OSError, ValueError) as e:
        logger.warning("idea verdict cache read failed: %s", e)
        return None


async def fetch_verdict(project_id: UUID, canvas: dict) -> dict:
    """Ask the model, store the answer, return it. Runs in a worker."""
    # Looked up on the module at call time (not imported by name) so it
    # stays patchable and always reflects the live service.
    from app.services import ai_service

    try:
        ai = ai_service.get_ai_service()
        verdict = await ai.chat_json(
            system_prompt=_PROMPT_PATH.read_text(encoding="utf-8").strip(),
            user_message=build_message(canvas),
        )
        ttl = TTL_VERDICT_SECONDS
    except ai_service.AIServiceError as e:
        verdict = {
            "passed": True,
            "reasoning": f"AI Mentor unavailable ({e}). Gate evaluated without AI.",
        }
        ttl = TTL_OUTAGE_SECONDS

    try:
        client = _client()
        try:
            await client.set(_key(project_id, canvas), json.dumps(verdict), ex=ttl)
        finally:
            await client.aclose()
    except (RedisError, OSError) as e:
        # The caller still has the verdict for this request; only the
        # hand-off to a later advance is affected.
        logger.warning("idea verdict cache write failed: %s", e)
    return verdict
