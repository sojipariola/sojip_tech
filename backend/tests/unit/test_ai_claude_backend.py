"""The Claude (anthropic) backend of AIService, with the SDK call faked."""
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from app.config import settings
from app.services.ai_service import AIBusyError, AIService, AIServiceError

pytestmark = pytest.mark.unit


def _reply(text="hello", stop_reason="end_turn"):
    blocks = [SimpleNamespace(type="thinking", thinking="")]
    if text is not None:
        blocks.append(SimpleNamespace(type="text", text=text))
    return SimpleNamespace(content=blocks, stop_reason=stop_reason)


class _FakeMessages:
    def __init__(self, result):
        self.result = result
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class _FakeClient:
    def __init__(self, result):
        self.messages = _FakeMessages(result)

    def with_options(self, **_):
        return self


@pytest.fixture
def claude(monkeypatch):
    monkeypatch.setattr(settings, "ai_backend", "anthropic")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(settings, "anthropic_model", "claude-haiku-5-5")

    def make(result):
        svc = AIService()
        svc._claude = _FakeClient(result)
        return svc

    return make


@pytest.mark.asyncio
async def test_sends_a_clean_claude_request(claude):
    svc = claude(_reply("Nice problem statement."))
    out = await svc.chat("/no_think\n\nYou are a mentor.", "Check my canvas", max_tokens=512)

    assert out == "Nice problem statement."
    call = svc._claude.messages.calls[0]
    assert call["model"] == "claude-haiku-5-5"
    assert call["system"] == "You are a mentor."  # Qwen's switch removed
    assert call["messages"] == [{"role": "user", "content": "Check my canvas"}]
    assert call["max_tokens"] >= 4096  # room for thinking on top of the reply
    assert call["output_config"] == {"effort": settings.anthropic_effort}
    assert "temperature" not in call


@pytest.mark.asyncio
async def test_json_mode_asks_for_json_and_parses_it(claude):
    svc = claude(_reply('```json\n{"passed": true, "question": null}\n```'))
    assert await svc.chat_json("Judge it.", "canvas", use_cache=False) == {
        "passed": True,
        "question": None,
    }
    assert "JSON object" in svc._claude.messages.calls[0]["system"]


@pytest.mark.asyncio
async def test_no_api_key_is_a_clear_error(monkeypatch, claude):
    svc = claude(_reply())
    svc._claude = None
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    with pytest.raises(AIServiceError, match="no Claude API key"):
        await svc.chat("sys", "msg")


@pytest.mark.asyncio
async def test_refusal_and_empty_replies_raise(claude):
    with pytest.raises(AIServiceError, match="declined"):
        await claude(_reply("", stop_reason="refusal")).chat("sys", "msg")
    with pytest.raises(AIServiceError, match="no text"):
        await claude(_reply(None)).chat("sys", "msg")


def _status_error(cls, code):
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls("error", response=httpx2.Response(code, request=req), body=None)


@pytest.mark.asyncio
async def test_api_errors_map_to_service_errors(claude):
    with pytest.raises(AIBusyError):
        await claude(_status_error(anthropic.RateLimitError, 429)).chat("s", "m")
    with pytest.raises(AIServiceError, match="key was rejected"):
        await claude(_status_error(anthropic.AuthenticationError, 401)).chat("s", "m")
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    with pytest.raises(AIServiceError, match="Couldn't reach"):
        await claude(anthropic.APIConnectionError(request=req)).chat("s", "m")


@pytest.mark.asyncio
async def test_slot_is_released_after_an_error(claude):
    svc = claude(_status_error(anthropic.AuthenticationError, 401))
    for _ in range(12):  # more than the slot count: a leak would hang here
        with pytest.raises(AIServiceError):
            await svc.chat("s", "m")
