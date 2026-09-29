"""
The AI mentor must never make the app feel frozen.

It used to: every model call had a 300-second timeout that was retried three
times (~15 minutes before an error), every call was allowed to generate 2,048
tokens, and extra clicks queued behind a slow request. These run against a real
slow HTTP server.
"""
import asyncio
import time

import pytest
import pytest_asyncio

from app.config import settings
from app.services import ai_service
from app.services.ai_service import AIBusyError, AIService, AIServiceError
from tests.unit._slow_ai import SlowAI


@pytest_asyncio.fixture
async def slow(monkeypatch):
    server = SlowAI()
    await server.start()
    monkeypatch.setattr(settings, "ollama_url", server.url)
    monkeypatch.setattr(settings, "ai_backend", "ollama")
    yield server
    await server.stop()


def _svc() -> AIService:
    return AIService()          # built AFTER the test pointed settings at the fake server


async def test_a_model_that_is_too_slow_is_abandoned_once_not_retried_three_times(slow):
    slow.delay = 5
    t0 = time.perf_counter()
    with pytest.raises(AIServiceError, match="did not answer within"):
        await _svc().chat("sys", "hi", timeout=0.5)
    elapsed = time.perf_counter() - t0
    assert elapsed < 1.5, f"gave up after {elapsed:.1f}s; a retry loop would take ~3x the timeout"
    assert len(slow.requests) == 1, "a timeout must not be retried — it would triple the wait and queue more work"


async def test_the_error_tells_people_what_to_do(slow):
    slow.delay = 5
    with pytest.raises(AIServiceError) as e:
        await _svc().chat("sys", "hi", timeout=0.3)
    assert "smaller model" in str(e.value) and "OLLAMA_MODEL" in str(e.value)


async def test_a_backend_that_is_not_up_yet_is_still_retried(monkeypatch):
    """Ollama may still be starting: that is worth retrying (quickly, here)."""
    monkeypatch.setattr(settings, "ollama_url", "http://127.0.0.1:1")     # nothing listens
    monkeypatch.setattr(ai_service, "_BACKOFF_SECONDS", (0.0, 0.0))
    with pytest.raises(AIServiceError, match="unreachable after 3 attempts"):
        await _svc().chat("sys", "hi", timeout=1)


async def test_default_timeout_comes_from_settings_and_is_bounded(slow, monkeypatch):
    assert settings.ai_timeout_seconds <= 180, "the default must not be a multi-minute freeze"
    monkeypatch.setattr(settings, "ai_timeout_seconds", 0.4)
    slow.delay = 5
    t0 = time.perf_counter()
    with pytest.raises(AIServiceError):
        await _svc().chat("sys", "hi")                    # no explicit timeout: the setting applies
    assert time.perf_counter() - t0 < 1.5


async def test_calls_are_capped_at_the_configured_token_count_unless_a_caller_asks_for_more(slow):
    svc = _svc()
    await svc.chat("sys", "hi")
    await svc.chat("sys", "hi", max_tokens=2048)
    assert slow.requests[0]["max_tokens"] == settings.ai_max_tokens
    assert slow.requests[1]["max_tokens"] == 2048


async def test_a_second_request_is_told_the_mentor_is_busy_instead_of_queueing_behind_a_slow_one(
    slow, monkeypatch
):
    monkeypatch.setattr(settings, "ai_max_concurrent", 1)
    monkeypatch.setattr(settings, "ai_queue_wait_seconds", 0.4)
    svc = _svc()
    slow.delay = 1.5
    first = asyncio.create_task(svc.chat("sys", "first", timeout=5))
    await asyncio.sleep(0.2)                              # the first is now being "thought about"

    t0 = time.perf_counter()
    with pytest.raises(AIBusyError, match="busy"):
        await svc.chat("sys", "second", timeout=5)
    assert time.perf_counter() - t0 < 1.0, "must fail fast, not wait for the slow request"
    assert len(slow.requests) == 1, "the busy request must never have reached the model"

    assert await first == slow.content                    # the first is unharmed …
    slow.delay = 0
    assert await svc.chat("sys", "third", timeout=5) == slow.content      # … and the slot frees up


async def test_a_busy_slot_is_released_even_when_the_call_fails(slow, monkeypatch):
    monkeypatch.setattr(settings, "ai_max_concurrent", 1)
    monkeypatch.setattr(settings, "ai_queue_wait_seconds", 0.3)
    svc = _svc()
    slow.delay = 5
    with pytest.raises(AIServiceError):
        await svc.chat("sys", "hi", timeout=0.3)          # times out …
    slow.delay = 0
    assert await svc.chat("sys", "hi", timeout=2) == slow.content   # … must not leave the slot held


async def test_the_whole_backend_stays_responsive_while_the_model_is_busy(slow, client):
    """The app must not freeze for everyone while one request waits on the model."""
    slow.delay = 2
    svc = _svc()
    pending = asyncio.create_task(svc.chat("sys", "hi", timeout=5))
    await asyncio.sleep(0.2)
    t0 = time.perf_counter()
    # An endpoint with no database/Redis dependency, so this measures the event
    # loop itself: if the model call blocked it, this would wait ~2s.
    r = await client.get("/openapi.json")
    took = time.perf_counter() - t0
    assert r.status_code == 200 and took < 1.0, f"a request took {took:.1f}s while the model was busy"
    assert not pending.done(), "…and the model call really was still in flight"
    await pending


def test_a_busy_mentor_is_handled_by_every_existing_AI_fallback():
    """Endpoints catch AIServiceError and fall back to 'evaluated without AI'."""
    assert issubclass(AIBusyError, AIServiceError)


def test_the_defaults_are_sane_for_a_single_cpu_model():
    assert settings.ai_max_concurrent == 1
    assert 5 <= settings.ai_queue_wait_seconds <= 30
    assert settings.ai_max_tokens <= 1024
