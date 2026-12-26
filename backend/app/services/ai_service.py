"""
The one place SOJIP talks to an AI model.

Three backends, picked by settings.ai_backend:
- "ollama" / "vllm": a local model behind an OpenAI-compatible HTTP API.
- "anthropic": Claude, through the official Anthropic SDK.

Callers only see chat() / chat_json() and AIServiceError, whichever is used.
"""
import asyncio
import hashlib
import json
import time
from typing import Any

import anthropic
import httpx

from app.config import settings


class AIServiceError(Exception):
    """Raised when the AI backend is unreachable or returns invalid data."""


class AIBusyError(AIServiceError):
    """The model is already working on another request and none freed up in time.
    A subclass, so existing `except AIServiceError` fallbacks handle it."""


# Qwen3 emits a separate `reasoning` field for its chain-of-thought when
# thinking mode is on. We want clean JSON output, not deliberation, so we
# prepend /no_think to every system prompt. See:
# https://qwen.readthedocs.io/en/latest/deployment/llama.cpp.html
NO_THINK = "/no_think"

# Transient network conditions worth a retry — a slow-to-load CPU model
# timing out, or the container still booting. HTTP error *responses*
# (4xx/5xx with a real body) are not retried: the request completed and
# retrying won't change the answer.
# Only failures to CONNECT are retried (Ollama may still be starting). A model
# that connected but didn't answer in time is too slow for this machine; asking
# again just triples the wait and queues more work behind it.
_RETRYABLE_EXCEPTIONS = (httpx.ConnectError, httpx.ConnectTimeout)
_MAX_ATTEMPTS = 3
_BACKOFF_SECONDS = (1.0, 2.0)  # sleep before attempt 2 and attempt 3

# In-process cache for chat_json calls. Gate checks are frequently repeated
# with unchanged input (a student re-clicking "check" without editing
# anything, or a flaky UI retry), and re-running a CPU-bound model for an
# identical prompt wastes real seconds. Keyed by a hash of the exact
# request; short TTL so genuinely-changed input never sees stale output.
_CACHE_TTL_SECONDS = 300.0
_CACHE_MAX_ENTRIES = 256


class AIService:
    def __init__(self) -> None:
        self.backend = settings.ai_backend
        self._claude: anthropic.AsyncAnthropic | None = None
        slots = settings.ai_max_concurrent
        if self.backend == "anthropic":
            self.base_url = ""
            self.model = settings.anthropic_model
            slots = max(slots, settings.anthropic_max_concurrent)
        elif self.backend == "vllm":
            self.base_url = settings.vllm_url
            self.model = settings.vllm_model
        else:
            self.base_url = settings.ollama_url
            self.model = settings.ollama_model

        # instance-level so tests (which construct a fresh AIService())
        # never see another test's cached entries.
        self._json_cache: dict[str, tuple[float, dict]] = {}
        # asyncio.Semaphore binds to the running loop on first use, so this is
        # safe to create here.
        self._slots = asyncio.Semaphore(max(1, slots))

    def _cache_get(self, key: str) -> dict | None:
        entry = self._json_cache.get(key)
        if entry is None:
            return None
        stored_at, value = entry
        if time.monotonic() - stored_at > _CACHE_TTL_SECONDS:
            self._json_cache.pop(key, None)
            return None
        return value

    def _cache_set(self, key: str, value: dict) -> None:
        if len(self._json_cache) >= _CACHE_MAX_ENTRIES:
            # Evict the oldest entry rather than growing unbounded.
            oldest_key = min(
                self._json_cache, key=lambda k: self._json_cache[k][0]
            )
            self._json_cache.pop(oldest_key, None)
        self._json_cache[key] = (time.monotonic(), value)

    async def _request(self, payload: dict[str, Any], timeout: float) -> dict:
        """POST to the model. Retries only connection failures; a timeout is final."""
        last_error: Exception | None = None
        for attempt in range(_MAX_ATTEMPTS):
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.post(f"{self.base_url}/chat/completions", json=payload)
                    response.raise_for_status()
                    return response.json()
            except httpx.HTTPStatusError as e:
                raise AIServiceError(
                    f"AI backend returned HTTP {e.response.status_code}: {e.response.text[:200]}"
                ) from e
            except _RETRYABLE_EXCEPTIONS as e:
                last_error = e
                if attempt < _MAX_ATTEMPTS - 1:
                    await asyncio.sleep(_BACKOFF_SECONDS[attempt])
                    continue
                raise AIServiceError(
                    f"AI backend unreachable after {_MAX_ATTEMPTS} attempts "
                    f"({type(e).__name__}): {e!r}"
                ) from e
            except httpx.TimeoutException as e:
                raise AIServiceError(
                    f"AI backend did not answer within {timeout:.0f}s — the model is too slow "
                    "for this machine. Use a smaller model (OLLAMA_MODEL) or a GPU."
                ) from e
            except httpx.HTTPError as e:
                raise AIServiceError(
                    f"AI backend unreachable ({type(e).__name__}): {e!r}"
                ) from e
        raise AIServiceError(f"AI backend gave no response: {last_error!r}")  # pragma: no cover

    async def chat(
        self,
        system_prompt: str,
        user_message: str,
        *,
        json_mode: bool = False,
        timeout: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """
        Send a chat request and return the assistant's text response.

        Retries up to `_MAX_ATTEMPTS` times, but only when it can't CONNECT.
        It does NOT retry a timeout (a model too slow once will be too slow
        again, and a retry triples the wait) or an HTTP error response. At
        most `ai_max_concurrent` calls run at once; others wait up to
        `ai_queue_wait_seconds`, then raise AIBusyError.

        If json_mode is True, requests structured JSON output. Note:
        Ollama's `response_format` support depends on the model.
        """
        if self.backend == "anthropic":
            return await self._chat_claude(
                system_prompt,
                user_message,
                json_mode=json_mode,
                timeout=timeout or settings.ai_timeout_seconds,
                max_tokens=max_tokens,
            )

        # Prepend /no_think so Qwen3 skips its reasoning preamble.
        effective_system = f"{NO_THINK}\n\n{system_prompt}"

        messages = [
            {"role": "system", "content": effective_system},
            {"role": "user", "content": user_message},
        ]

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": settings.ai_temperature,
            "max_tokens": max_tokens or settings.ai_max_tokens,
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        timeout = timeout or settings.ai_timeout_seconds

        # Wait a bounded time for a free slot. Ollama runs a big model one
        # request at a time, so unbounded waiting = every extra click queues
        # behind a slow one and the whole app looks frozen.
        try:
            await asyncio.wait_for(self._slots.acquire(), timeout=settings.ai_queue_wait_seconds)
        except TimeoutError as e:
            raise AIBusyError(
                "The AI mentor is busy with another request. Please try again in a minute."
            ) from e
        try:
            data = await self._request(payload, timeout)
        finally:
            self._slots.release()

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as e:
            raise AIServiceError(f"Unexpected AI response shape: {data}") from e

        if not content:
            raise AIServiceError(
                f"AI returned empty content. Full response: {json.dumps(data)[:500]}"
            )

        return content

    def _claude_client(self) -> anthropic.AsyncAnthropic:
        if not settings.anthropic_api_key:
            raise AIServiceError("The AI mentor isn't set up: no Claude API key is configured.")
        if self._claude is None:
            self._claude = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
        return self._claude

    async def _chat_claude(
        self,
        system_prompt: str,
        user_message: str,
        *,
        json_mode: bool,
        timeout: float,
        max_tokens: int | None,
    ) -> str:
        """One Claude Messages API call, with errors mapped to AIServiceError."""
        client = self._claude_client()
        # Prompts written for Qwen carry a /no_think switch; Claude doesn't use it.
        system = system_prompt.replace(NO_THINK, "").strip()
        user = user_message.replace(NO_THINK, "").strip() or "(empty)"
        if json_mode:
            system += (
                "\n\nReply with a single JSON object only: no prose before or after it, "
                "and no code fences."
            )
        # Thinking shares max_tokens with the reply, so callers' small caps
        # (sized for a CPU model's reply alone) get room on top.
        budget = max(max_tokens or settings.ai_max_tokens, 4096)

        try:
            await asyncio.wait_for(self._slots.acquire(), timeout=settings.ai_queue_wait_seconds)
        except TimeoutError as e:
            raise AIBusyError(
                "The AI mentor is busy with another request. Please try again in a minute."
            ) from e
        try:
            response = await client.with_options(timeout=timeout).messages.create(
                model=self.model,
                max_tokens=budget,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"effort": settings.anthropic_effort},
            )
        except anthropic.APITimeoutError as e:
            raise AIServiceError(
                f"The AI mentor did not answer within {timeout:.0f}s. Please try again."
            ) from e
        except anthropic.RateLimitError as e:
            raise AIBusyError(
                "The AI mentor is handling a lot of requests. Please try again in a minute."
            ) from e
        except anthropic.AuthenticationError as e:
            raise AIServiceError("The AI mentor's Claude API key was rejected.") from e
        except anthropic.APIStatusError as e:
            raise AIServiceError(f"Claude API returned HTTP {e.status_code}.") from e
        except anthropic.APIConnectionError as e:
            raise AIServiceError("Couldn't reach the Claude API.") from e
        finally:
            self._slots.release()

        if response.stop_reason == "refusal":
            raise AIServiceError("The AI mentor declined to answer this request.")
        text = "".join(b.text for b in response.content if b.type == "text").strip()
        if not text:
            raise AIServiceError(f"Claude returned no text (stop_reason={response.stop_reason}).")
        return text

    async def chat_json(
        self,
        system_prompt: str,
        user_message: str,
        *,
        timeout: float | None = None,
        max_tokens: int | None = None,
        use_cache: bool = True,
    ) -> dict:
        """
        Send a chat request and parse the response as JSON.

        Strips markdown fences if the model wraps its output in
        ```json ... ```. Also tries to recover from truncated JSON by
        finding the last complete closing brace.

        Requests json_mode from the backend (Ollama honors
        `response_format` for models that support it, and ignores it
        harmlessly otherwise — the markdown-fence stripping and repair
        below still run as a fallback either way).

        Identical (system_prompt, user_message, model) calls are served
        from a short-lived cache by default; pass use_cache=False for
        anything that must always hit the model fresh.
        """
        cache_key = None
        if use_cache:
            cache_key = hashlib.sha256(
                f"{self.model}\x00{system_prompt}\x00{user_message}".encode()
            ).hexdigest()
            cached = self._cache_get(cache_key)
            if cached is not None:
                return cached

        raw = await self.chat(
            system_prompt,
            user_message,
            json_mode=True,
            timeout=timeout,
            max_tokens=max_tokens,
        )

        # Strip markdown fences
        text = raw.strip()
        if text.startswith("```"):
            # Remove leading ```json or ```
            if "\n" in text:
                text = text.split("\n", 1)[1]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()

        parsed: dict | None = None

        # Try direct parse
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            pass

        # Try to recover truncated JSON by finding the last balanced brace
        if parsed is None:
            last_brace = text.rfind("}")
            if last_brace > 0:
                candidate = text[: last_brace + 1]
                try:
                    parsed = json.loads(candidate)
                except json.JSONDecodeError:
                    pass

        # Fallback: repair truncated JSON by closing dangling strings and brackets.
        if parsed is None:
            parsed = _repair_truncated_json(text)

        if parsed is None:
            raise AIServiceError(
                f"AI returned non-JSON content (first 300 chars): {raw[:300]}"
            )

        if cache_key is not None:
            self._cache_set(cache_key, parsed)

        return parsed


    async def critique_field(
        self,
        *,
        field_name: str,
        field_prompt: str,
        field_value: str,
        timeout: float | None = None,
    ) -> dict:
        """
        Ask the AI Mentor for a per-field critique.

        Returns {"severity": str, "body": str}.
        Falls back to a safe default if the AI is unreachable.
        """
        from pathlib import Path as _Path

        prompt_path = (
            _Path(__file__).parent.parent / "prompts" / "field_critique.txt"
        )
        system_prompt = prompt_path.read_text(encoding="utf-8").strip()

        user_message = (
            f"Field: {field_name}\n"
            f"Question this field must answer: {field_prompt}\n\n"
            f"Student's current answer:\n{field_value or '(empty)'}\n"
        )

        try:
            return await self.chat_json(
                system_prompt=system_prompt,
                user_message=user_message,
                timeout=timeout,
                # A field critique is {severity, body} — a couple of
                # sentences, not a full gate report. Capping this well
                # below the 2048-token gate-check default cuts real
                # wall-clock time on CPU inference.
                max_tokens=512,
            )
        except AIServiceError:
            return {
                "severity": "info",
                "body": "AI critique unavailable right now. Please try again later.",
            }


_ai_service: AIService | None = None


def get_ai_service() -> AIService:
    global _ai_service
    if _ai_service is None:
        _ai_service = AIService()
    return _ai_service


def _repair_truncated_json(text: str) -> dict | None:
    """
    Best-effort repair for JSON truncated mid-stream.

    Walks the string tracking string/escape state and bracket depth, then
    closes any open strings and appends the missing closing brackets.
    """
    if not text.strip():
        return None

    in_string = False
    escape = False
    stack: list[str] = []

    for ch in text:
        if escape:
            escape = False
            continue
        if ch == "\\":
            if in_string:
                escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack:
                stack.pop()

    suffix = ""
    if in_string:
        suffix += '"'
    stripped = (text + suffix).rstrip()
    if stripped.endswith(","):
        stripped = stripped[:-1]
    elif stripped.endswith(":"):
        stripped += " null"

    closers = {"{": "}", "[": "]"}
    while stack:
        opener = stack.pop()
        stripped += closers[opener]

    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        return None
