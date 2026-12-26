"""
"Continue with Sojip Skillpath": sign in with a Skillpath account (single sign-on).

Skillpath (www.sojip.tech) is the OAuth 2.0 provider; this is the client side:

  GET  /auth/skillpath/status    — is it switched on? (the buttons show only if so)
  GET  /auth/skillpath/start     — browser goes here; we send it to Skillpath's consent page
  GET  /auth/skillpath/callback  — Skillpath sends it back with a one-time code; we swap the
                                   code (server to server, with our client secret) for the
                                   person's confirmed email, find or create their account and
                                   hand the browser a one-time login code
  POST /auth/skillpath/exchange  — the /auth/skillpath page swaps that code for a session token

Safety:
  * `state` is signed by us, expires in 10 minutes AND names a nonce that must match an
    HttpOnly cookie set by /start in this same browser, so nobody can make someone else's
    browser finish a sign-in they started (login CSRF).
  * Only an email Skillpath reports as confirmed is used to find or create the account.
    This site doesn't confirm addresses at sign-up, so an existing account here with that
    address is linked: the person who proved they own the address gets it.
  * New accounts are created only after the person ticked this site's Terms box (`terms=1`
    on /start), in the configured open-registration institution, as a student.
  * The session token never appears in a URL: the browser gets a one-time code that works
    for 60 seconds, kept in Redis.
"""
import hashlib
import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.database import get_db
from app.core.errors import ensure_access
from app.core.security import create_access_token, hash_password
from app.legal import TERMS_VERSION
from app.models.tenant import REGISTRATION_OPEN, Tenant
from app.models.user import User
from app.schemas.auth import TokenResponse

logger = logging.getLogger(__name__)
router = APIRouter()

_STATE_PURPOSE = "skillpath_sso"
_STATE_TTL = timedelta(minutes=10)
_COOKIE = "sojip_skillpath_sso"
_COOKIE_PATH = "/api/v1/auth/skillpath"
_LOGIN_CODE_TTL_SECONDS = 60


def enabled() -> bool:
    return bool(settings.skillpath_sso_url and settings.skillpath_client_secret)


def redirect_uri() -> str:
    return f"{settings.api_base_url.rstrip('/')}/api/v1/auth/skillpath/callback"


def _redis() -> Redis:
    return Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2,
                          decode_responses=True)


def _code_key(code: str) -> str:
    return "skillpath_sso:login:" + hashlib.sha256(code.encode()).hexdigest()


def _front(path: str, **query: str) -> RedirectResponse:
    url = settings.frontend_url.rstrip("/") + path + (f"?{urlencode(query)}" if query else "")
    response = RedirectResponse(url, status_code=status.HTTP_302_FOUND)
    response.delete_cookie(_COOKIE, path=_COOKIE_PATH)
    return response


class SsoStatus(BaseModel):
    enabled: bool


class ExchangeIn(BaseModel):
    code: str = Field(min_length=10, max_length=200)


@router.get("/skillpath/status", response_model=SsoStatus)
async def skillpath_status() -> SsoStatus:
    return SsoStatus(enabled=enabled())


@router.get("/skillpath/start")
async def skillpath_start(terms: int = 0) -> RedirectResponse:
    if not enabled():
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            "Signing in with Sojip Skillpath isn't available.")
    nonce = secrets.token_urlsafe(24)
    now = datetime.now(UTC)
    state = jwt.encode(
        {"purpose": _STATE_PURPOSE, "nonce": nonce, "terms": bool(terms),
         "iat": now, "exp": now + _STATE_TTL},
        settings.secret_key, algorithm=settings.jwt_algorithm,
    )
    query = urlencode({"client_id": settings.skillpath_client_id,
                       "redirect_uri": redirect_uri(), "state": state})
    response = RedirectResponse(f"{settings.skillpath_sso_url.rstrip('/')}/sso/authorize?{query}",
                                status_code=status.HTTP_302_FOUND)
    response.set_cookie(_COOKIE, nonce, max_age=int(_STATE_TTL.total_seconds()),
                        path=_COOKIE_PATH, httponly=True, samesite="lax",
                        secure=settings.api_base_url.startswith("https://"))
    return response


@router.get("/skillpath/callback")
async def skillpath_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    if not enabled():
        return _front("/login", skillpath="failed")
    try:
        claims = jwt.decode(state or "", settings.secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        return _front("/login", skillpath="expired")
    cookie = request.cookies.get(_COOKIE, "")
    if claims.get("purpose") != _STATE_PURPOSE or not cookie or not hmac.compare_digest(
            str(claims.get("nonce", "")), cookie):
        return _front("/login", skillpath="expired")
    if error or not code:
        return _front("/login", skillpath="cancelled")

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{settings.skillpath_sso_url.rstrip('/')}/api/sso/token",
                json={"client_id": settings.skillpath_client_id,
                      "client_secret": settings.skillpath_client_secret,
                      "code": code, "redirect_uri": redirect_uri()},
            )
    except httpx.HTTPError as e:
        logger.error("Skillpath sign-in: token request failed: %s", e)
        return _front("/login", skillpath="failed")
    if resp.status_code != 200:
        logger.warning("Skillpath sign-in: token request refused (%s)", resp.status_code)
        return _front("/login", skillpath="failed")
    info = resp.json()
    email = str(info.get("email") or "").strip().lower()
    if not email or info.get("email_verified") is not True:
        return _front("/login", skillpath="failed")

    tenant = (await db.execute(
        select(Tenant).where(Tenant.slug == settings.skillpath_sso_tenant)
    )).scalar_one_or_none()
    if tenant is None:
        logger.error("Skillpath sign-in: tenant %r not found", settings.skillpath_sso_tenant)
        return _front("/login", skillpath="failed")

    user = (await db.execute(
        select(User).where(User.tenant_id == tenant.id, func.lower(User.email) == email)
    )).scalar_one_or_none()
    if user is None:
        if not claims.get("terms"):
            return _front("/register", skillpath="terms")
        if tenant.registration_mode != REGISTRATION_OPEN or not tenant.is_active:
            return _front("/login", skillpath="failed")
        name = str(info.get("name") or "").strip()[:255] or email.split("@")[0]
        user = User(
            tenant_id=tenant.id, email=email, full_name=name,
            # No usable password: it signs in through Skillpath (or sets one via "Forgot password").
            hashed_password=hash_password(secrets.token_urlsafe(32)),
            role="student", skill_tier="beginner",
            terms_accepted_at=datetime.now(UTC), terms_version=TERMS_VERSION,
        )
        db.add(user)
        await db.flush()  # get_db commits when the request succeeds

    try:
        ensure_access(role=user.role, user_active=user.is_active, tenant_active=tenant.is_active)
    except HTTPException:
        return _front("/login", skillpath="blocked")
    token, expires_in = create_access_token(
        user_id=user.id, tenant_id=user.tenant_id, role=user.role, skill_tier=user.skill_tier,
    )
    login_code = secrets.token_urlsafe(32)
    try:
        client = _redis()
        try:
            await client.set(_code_key(login_code), f"{expires_in}:{token}",
                             ex=_LOGIN_CODE_TTL_SECONDS)
        finally:
            await client.aclose()
    except (RedisError, OSError) as e:
        logger.error("Skillpath sign-in: couldn't store the login code: %s", e)
        return _front("/login", skillpath="failed")
    return _front("/auth/skillpath", code=login_code)


@router.post("/skillpath/exchange", response_model=TokenResponse)
async def skillpath_exchange(body: ExchangeIn) -> TokenResponse:
    invalid = HTTPException(status.HTTP_400_BAD_REQUEST,
                            "This sign-in link has expired. Continue with Sojip Skillpath again.")
    try:
        client = _redis()
        try:
            value = await client.getdel(_code_key(body.code))
        finally:
            await client.aclose()
    except (RedisError, OSError):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "Sign-in is briefly unavailable. Try again.")
    if not value:
        raise invalid
    expires_in, token = value.split(":", 1)
    return TokenResponse(access_token=token, expires_in=int(expires_in))
