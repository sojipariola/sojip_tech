"""
Throttling for sign-in and password reset.

How it works, and why each choice:

* An attempt is COUNTED FIRST, atomically, and only then is the password
  checked. Counting failures afterwards would let a burst of parallel guesses
  all pass the check before any of them was recorded. Each counter is one
  Redis Lua script (INCR + set-expiry), so 100 simultaneous requests still
  see 1, 2, 3 … 100.
* A successful sign-in GIVES ITS ATTEMPT BACK. A whole school shares one public
  IP; the students who type their password correctly must not use up the
  budget of the one who doesn't.
* Three independent limits, because they stop three different attacks:
      account + address   one person guessing one account
      address             one machine trying many accounts (credential stuffing)
      account, any addr   guesses spread across many addresses
  The first one is keyed on the address as well on purpose: an attacker
  cannot lock the real owner out of their own account from somewhere else.
* Accounts that do not exist are counted exactly like ones that do, so the
  limiter cannot be used to discover who has an account.
* Blocked requests are rejected BEFORE the password is checked, so nobody can
  learn whether a guess was right while locked out.
* Keys hold a hash of the account, never the email itself.
* If Redis is unreachable the limiter FAILS OPEN (logs a warning). Throttling
  is a defence; it must never become the reason nobody can sign in.
"""
import hashlib
import logging
from dataclasses import dataclass

from fastapi import HTTPException, Request, status
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import settings

logger = logging.getLogger("sojip.ratelimit")

# INCR, and make sure the key can never outlive its window: set the expiry on
# the first hit, and re-set it if a key is ever found without one (a crash
# between INCR and EXPIRE would otherwise lock that key forever).
_HIT = """
local c = redis.call('INCR', KEYS[1])
local ttl = redis.call('TTL', KEYS[1])
if c == 1 or ttl < 0 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
  ttl = tonumber(ARGV[1])
end
return {c, ttl}
"""

# Give one attempt back (a successful sign-in), never going below zero.
_RELEASE = """
if redis.call('EXISTS', KEYS[1]) == 1 then
  local c = redis.call('DECR', KEYS[1])
  if c <= 0 then redis.call('DEL', KEYS[1]) end
  return c
end
return 0
"""


@dataclass(frozen=True)
class Rule:
    key: str
    limit: int
    window: int  # seconds


def client_ip(request: Request) -> str:
    """The caller's address.

    With no trusted proxy the socket address is used and X-Forwarded-For is
    IGNORED (anyone can send that header). With N trusted proxies the address
    is the Nth entry from the right — the one the outermost proxy appended
    itself — so extra values a client prepends to spoof an address are ignored.
    """
    hops = settings.trusted_proxy_hops
    if hops > 0:
        header = request.headers.get("x-forwarded-for", "")
        parts = [p.strip() for p in header.split(",") if p.strip()]
        if len(parts) >= hops:
            return parts[-hops]
    return request.client.host if request.client else "unknown"


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).lower().encode()).hexdigest()[:32]


class Throttle:
    """A set of counters one request has used. Call `succeeded()` after a
    good sign-in to give the attempt back."""

    def __init__(self, keys: list[str]):
        self._keys = keys

    async def succeeded(self) -> None:
        if not self._keys:
            return
        try:
            client = _client()
            try:
                for key in self._keys:
                    await client.eval(_RELEASE, 1, key)
            finally:
                await client.aclose()
        except (RedisError, OSError) as e:
            logger.warning("rate limiter could not release attempts: %s", e)


def _client() -> Redis:
    # Short timeouts: a slow Redis must not make sign-in slow. Created per
    # call — sign-in is low-volume, and a shared client would be bound to one
    # event loop.
    return Redis.from_url(
        settings.redis_url, socket_connect_timeout=1, socket_timeout=1, decode_responses=True
    )


async def consume(rules: list[Rule]) -> tuple[Throttle, int]:
    """Count one attempt against every rule.

    Returns (throttle, retry_after). retry_after is 0 when the attempt is
    allowed, otherwise the seconds until the longest-exceeded window ends.
    Fails open (allowed, nothing to release) if Redis is unavailable.
    """
    if not settings.rate_limit_enabled:
        return Throttle([]), 0
    try:
        client = _client()
        try:
            retry_after = 0
            for rule in rules:
                count, ttl = await client.eval(_HIT, 1, rule.key, rule.window)
                if int(count) > rule.limit:
                    retry_after = max(retry_after, int(ttl))
        finally:
            await client.aclose()
    except (RedisError, OSError) as e:
        logger.warning("rate limiter unavailable, allowing request: %s", e)
        return Throttle([]), 0
    return Throttle([r.key for r in rules]), retry_after


def _too_many(retry_after: int, what: str) -> HTTPException:
    minutes = max(1, -(-retry_after // 60))  # round up
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"Too many {what}. Try again in {minutes} minute{'s' if minutes != 1 else ''}.",
        headers={"Retry-After": str(max(1, retry_after))},
    )


async def throttle_login(request: Request, tenant_slug: str, email: str) -> Throttle:
    """Call at the top of sign-in. Raises 429 if blocked; otherwise returns a
    Throttle to `succeeded()` once the password has been verified."""
    ip = client_ip(request)
    rules = [
        Rule(f"rl:login:acctip:{_digest(tenant_slug, email, ip)}",
             settings.login_attempts_per_account_ip, settings.login_window_seconds),
        Rule(f"rl:login:ip:{_digest(ip)}",
             settings.login_attempts_per_ip, settings.login_window_seconds),
        Rule(f"rl:login:acct:{_digest(tenant_slug, email)}",
             settings.login_attempts_per_account, settings.login_account_window_seconds),
    ]
    throttle, retry_after = await consume(rules)
    if retry_after:
        logger.warning(
            "sign-in blocked (tenant=%s ip=%s retry_after=%ss)", tenant_slug, ip, retry_after
        )
        raise _too_many(retry_after, "failed sign-in attempts")
    return throttle


async def throttle_reset_request(request: Request, tenant_slug: str, email: str) -> None:
    """Call at the top of forgot-password. Counts requests whether or not the
    account exists, so it can't be used to find out."""
    ip = client_ip(request)
    rules = [
        Rule(f"rl:reset:acctip:{_digest(tenant_slug, email, ip)}",
             settings.reset_requests_per_account_ip, settings.reset_window_seconds),
        Rule(f"rl:reset:ip:{_digest(ip)}",
             settings.reset_requests_per_ip, settings.reset_window_seconds),
    ]
    _, retry_after = await consume(rules)
    if retry_after:
        raise _too_many(retry_after, "password-reset requests")


async def throttle_action(name: str, subject: str, limit: int, window: int, what: str) -> Throttle:
    """Limit a named action for one subject (e.g. a user id): `limit` attempts
    per `window` seconds. Raises 429 when exceeded; otherwise returns a
    Throttle whose `succeeded()` gives the attempt back."""
    throttle, retry_after = await consume([Rule(f"rl:{name}:{_digest(subject)}", limit, window)])
    if retry_after:
        raise _too_many(retry_after, what)
    return throttle
