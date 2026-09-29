"""
Integration tests — sign-in and password-reset throttling.

Each test is an attack (or a legitimate user the defence must NOT hurt),
run against a real Redis. Limits are lowered per test so they stay fast.
"""
import asyncio

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from redis.exceptions import RedisError
from starlette.requests import Request

from app.config import settings
from app.main import app
from app.services.rate_limiter import Rule, client_ip, consume
from tests.integration._helpers import API, PASSWORD

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture(autouse=True)
async def _need_redis():
    """These tests exercise Redis itself; skip cleanly where there isn't one."""
    try:
        r = Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        await r.ping()
        await r.aclose()
    except (RedisError, OSError):
        pytest.skip("Redis is not reachable")


def _from(ip: str) -> AsyncClient:
    """A client that appears to connect from `ip`. Shares the `client`
    fixture's dependency overrides, so request `client` in the test too."""
    return AsyncClient(transport=ASGITransport(app=app, client=(ip, 4000)), base_url="http://test")


async def _login(c, email, password=PASSWORD, slug="school-b"):
    return await c.post(f"{API}/auth/login",
                        json={"tenant_slug": slug, "email": email, "password": password})


# ─── guessing one account ────────────────────────────────

async def test_repeated_wrong_passwords_are_blocked_and_the_right_one_is_not_even_checked(
    client, world, monkeypatch
):
    monkeypatch.setattr(settings, "login_attempts_per_account_ip", 3)
    codes = [(await _login(client, "student@b.edu", "wrong")).status_code for _ in range(3)]
    assert codes == [401, 401, 401]

    blocked = await _login(client, "student@b.edu", PASSWORD)     # the CORRECT password
    assert blocked.status_code == 429
    assert "access_token" not in blocked.text, "a locked-out caller must not learn the guess was right"
    assert int(blocked.headers["Retry-After"]) > 0
    assert blocked.json()["detail"] == "Too many failed sign-in attempts. Try again in 15 minutes."


async def test_unknown_accounts_are_throttled_exactly_like_real_ones(client, world, monkeypatch):
    """Otherwise the limiter itself would reveal who has an account."""
    monkeypatch.setattr(settings, "login_attempts_per_account_ip", 3)
    real = [await _login(client, "student@b.edu", "wrong") for _ in range(4)]
    ghost = [await _login(client, "nobody-here@b.edu", "wrong") for _ in range(4)]
    assert [r.status_code for r in real] == [r.status_code for r in ghost] == [401, 401, 401, 429]
    assert real[-1].json() == ghost[-1].json()


async def test_an_attacker_cannot_lock_the_real_owner_out_from_another_address(
    client, world, monkeypatch
):
    monkeypatch.setattr(settings, "login_attempts_per_account_ip", 3)
    async with _from("203.0.113.66") as attacker:
        for _ in range(3):
            await _login(attacker, "student@b.edu", "guess")
        assert (await _login(attacker, "student@b.edu", "guess")).status_code == 429

    async with _from("198.51.100.7") as owner:
        assert (await _login(owner, "student@b.edu")).status_code == 200


async def test_guessing_spread_across_many_addresses_is_caught_by_the_account_wide_limit(
    client, world, monkeypatch
):
    monkeypatch.setattr(settings, "login_attempts_per_account", 3)
    for i in range(3):
        async with _from(f"203.0.113.{i + 1}") as c:
            assert (await _login(c, "student@b.edu", "guess")).status_code == 401
    async with _from("203.0.113.99") as fresh:              # a never-seen address …
        assert (await _login(fresh, "student@b.edu", PASSWORD)).status_code == 429   # … still blocked


async def test_one_address_trying_many_accounts_is_caught_by_the_address_limit(
    client, world, monkeypatch
):
    monkeypatch.setattr(settings, "login_attempts_per_ip", 3)
    tries = [("school-a", "admin@a.edu"), ("school-a", "teacher@a.edu"),
             ("school-a", "student@a.edu"), ("school-b", "admin@b.edu")]
    codes = [(await _login(client, e, "guess", slug=s)).status_code for s, e in tries]
    assert codes == [401, 401, 401, 429]


# ─── the people it must not hurt ─────────────────────────

async def test_correct_sign_ins_never_use_up_the_budget(client, world, monkeypatch):
    """A class sharing one school address all signing in correctly."""
    monkeypatch.setattr(settings, "login_attempts_per_account_ip", 3)
    monkeypatch.setattr(settings, "login_attempts_per_ip", 3)
    monkeypatch.setattr(settings, "login_attempts_per_account", 3)
    for _ in range(12):
        assert (await _login(client, "student@b.edu")).status_code == 200


async def test_a_success_refunds_only_its_own_attempt_it_does_not_erase_earlier_failures(
    client, world, monkeypatch
):
    monkeypatch.setattr(settings, "login_attempts_per_account_ip", 3)
    assert (await _login(client, "student@b.edu", "wrong")).status_code == 401
    assert (await _login(client, "student@b.edu", "wrong")).status_code == 401
    assert (await _login(client, "student@b.edu")).status_code == 200
    assert (await _login(client, "student@b.edu", "wrong")).status_code == 401   # 3rd failure
    assert (await _login(client, "student@b.edu", "wrong")).status_code == 429   # 4th


async def test_the_block_lifts_when_the_window_ends(client, world, monkeypatch):
    monkeypatch.setattr(settings, "login_attempts_per_account_ip", 2)
    monkeypatch.setattr(settings, "login_window_seconds", 1)
    for _ in range(2):
        await _login(client, "student@b.edu", "wrong")
    assert (await _login(client, "student@b.edu", "wrong")).status_code == 429
    await asyncio.sleep(1.3)
    assert (await _login(client, "student@b.edu")).status_code == 200


# ─── the mechanism itself ────────────────────────────────

async def test_fifty_simultaneous_guesses_cannot_slip_past_a_limit_of_ten():
    """Counting AFTER checking would let a burst all pass first. Counting
    first, atomically, makes exactly `limit` of them through."""
    rule = Rule("rl:test:burst", limit=10, window=30)
    results = await asyncio.gather(*[consume([rule]) for _ in range(50)])
    allowed = sum(1 for _, retry_after in results if retry_after == 0)
    assert allowed == 10, f"{allowed} of 50 simultaneous attempts were allowed"


async def test_a_counter_that_lost_its_expiry_heals_instead_of_locking_forever():
    """A crash between INCR and EXPIRE would leave a key with no TTL."""
    r = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        await r.set("rl:test:immortal", 9)                      # count already over, no TTL
        assert await r.ttl("rl:test:immortal") == -1
        _, retry_after = await consume([Rule("rl:test:immortal", limit=5, window=20)])
        ttl = await r.ttl("rl:test:immortal")
    finally:
        await r.aclose()
    assert retry_after > 0 and 0 < ttl <= 20, "the block must end; it must not be permanent"


async def test_redis_keys_never_contain_the_email_or_the_address(client, world):
    await _login(client, "student@b.edu", "wrong")
    r = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        keys = [k async for k in r.scan_iter("rl:login:*")]
        ttls = [await r.ttl(k) for k in keys]
    finally:
        await r.aclose()
    assert len(keys) == 3
    assert not any("student@b.edu" in k or "127.0.0.1" in k for k in keys)
    assert all(t > 0 for t in ttls), "every counter must expire"


# ─── availability ────────────────────────────────────────

async def test_when_redis_is_down_people_can_still_sign_in(client, world, monkeypatch, caplog):
    monkeypatch.setattr(settings, "redis_url", "redis://127.0.0.1:1/0")    # nothing listens here
    with caplog.at_level("WARNING", logger="sojip.ratelimit"):
        ok = await _login(client, "student@b.edu")
        bad = await _login(client, "student@b.edu", "wrong")
    assert ok.status_code == 200, "a Redis outage must not lock everyone out"
    assert bad.status_code == 401, "and must not turn a wrong password into a server error"
    assert "rate limiter unavailable" in caplog.text


async def test_the_limiter_can_be_switched_off(client, world, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", False)
    monkeypatch.setattr(settings, "login_attempts_per_account_ip", 1)
    codes = {(await _login(client, "student@b.edu", "wrong")).status_code for _ in range(5)}
    assert codes == {401}


# ─── password-reset requests ─────────────────────────────

async def test_reset_requests_are_throttled_without_revealing_whether_the_account_exists(
    client, world, monkeypatch
):
    monkeypatch.setattr(settings, "reset_requests_per_account_ip", 3)
    async def ask(email):
        return await client.post(f"{API}/auth/forgot-password",
                                 json={"tenant_slug": "school-b", "email": email})
    real = [await ask("student@b.edu") for _ in range(4)]
    ghost = [await ask("nobody-here@b.edu") for _ in range(4)]
    assert [r.status_code for r in real] == [r.status_code for r in ghost] == [200, 200, 200, 429]
    assert real[0].json() == ghost[0].json(), "the normal answer is identical either way"
    assert real[-1].json() == ghost[-1].json()
    assert "Retry-After" in real[-1].headers


# ─── working out who is calling ──────────────────────────

def _request(xff: str | None, peer: str = "10.0.0.5") -> Request:
    headers = [(b"x-forwarded-for", xff.encode())] if xff is not None else []
    return Request({"type": "http", "headers": headers, "client": (peer, 1234)})


async def test_x_forwarded_for_is_ignored_unless_a_proxy_is_trusted(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_hops", 0)
    assert client_ip(_request("6.6.6.6")) == "10.0.0.5", "anyone can send this header"


async def test_behind_one_proxy_the_address_the_proxy_appended_is_used(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    assert client_ip(_request("1.1.1.1, 2.2.2.2, 9.9.9.9")) == "9.9.9.9", (
        "entries a client prepends to spoof an address must be ignored")
    monkeypatch.setattr(settings, "trusted_proxy_hops", 2)
    assert client_ip(_request("1.1.1.1, 2.2.2.2, 9.9.9.9")) == "2.2.2.2"


async def test_a_missing_or_short_forwarded_header_falls_back_to_the_socket_address(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_hops", 2)
    assert client_ip(_request(None)) == "10.0.0.5"
    assert client_ip(_request("9.9.9.9")) == "10.0.0.5"     # fewer entries than trusted hops

