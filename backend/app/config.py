import logging
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Core
    environment: str = "development"
    secret_key: str = "dev-secret-key-change-in-production"
    api_base_url: str = "http://localhost:8020"

    # Database
    database_url: str = "postgresql+asyncpg://sojip_user:sojip_pass@postgres:5432/sojip_db"
    redis_url: str = "redis://redis:6379/0"

    # Auth
    jwt_algorithm: str = "HS256"
    jwt_expiry_hours: int = 24

    # Outgoing email over SMTP — every provider (Resend, Brevo, Postmark,
    # Amazon SES, Mailgun, Gmail/Workspace…) offers SMTP, so one implementation
    # covers them all. Leave SMTP_HOST empty in development and messages are
    # logged instead; in production an empty SMTP_HOST means NO email is sent.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    # "starttls" (port 587), "ssl" (port 465) or "none" (local mail catchers
    # only — credentials are refused over an unencrypted connection).
    smtp_security: str = "starttls"
    smtp_from: str = "SOJIP <no-reply@sojip.tech>"
    smtp_timeout_seconds: int = 10
    # Shown in "your email was changed" notices so someone who didn't do it has
    # somewhere to go. Empty = the notice points them to their administrator.
    support_email: str = ""

    # Abuse protection (sign-in and password-reset throttling; see
    # app/services/rate_limiter.py). Counters live in Redis and every limit
    # is per rolling window; if Redis is down the limiter fails OPEN so an
    # outage can't lock everyone out.
    rate_limit_enabled: bool = True
    # How many reverse proxies sit between the internet and the API. 0 = the
    # socket address is the client (dev). Behind one proxy (Caddy/nginx) set
    # 1 so the client IP is read from X-Forwarded-For; leaving it 0 there
    # makes EVERY user look like the proxy and share one limit.
    trusted_proxy_hops: int = 0
    login_attempts_per_account_ip: int = 8      # one person guessing one account
    login_attempts_per_ip: int = 100            # one address trying many accounts
    login_attempts_per_account: int = 30        # many addresses guessing one account
    login_window_seconds: int = 900             # 15 min (account+IP, IP)
    login_account_window_seconds: int = 3600    # 1 h (account across all IPs)
    reset_requests_per_account_ip: int = 5
    reset_requests_per_ip: int = 20
    reset_window_seconds: int = 3600

    # AI Serving: "ollama" (local), "vllm" (local GPU) or "anthropic" (Claude API)
    ai_backend: str = "ollama"
    # Claude API, used when ai_backend == "anthropic". The key is read from
    # ANTHROPIC_API_KEY; it is never logged or returned to clients.
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"
    # How hard Claude thinks before answering: low keeps mentor replies quick.
    anthropic_effort: str = "low"
    # Hosted models answer many requests at once, unlike a CPU model.
    anthropic_max_concurrent: int = 8
    ollama_url: str = "http://ollama:11434/v1"
    ollama_model: str = "qwen3:8b"
    vllm_url: str = "http://vllm:8000/v1"
    vllm_model: str = "Qwen/Qwen3-8B-Instruct"
    ai_context_length: int = 8192
    ai_max_tokens: int = 1024
    ai_temperature: float = 0.7
    # How long ONE model call may take before we give up on it. A model that
    # can't answer inside this on the machine it runs on won't answer on a
    # retry either, so timeouts are never retried (see ai_service).
    ai_timeout_seconds: float = 120.0
    # A big model on CPU handles about one request at a time. Extra requests
    # wait at most `ai_queue_wait_seconds` for a free slot, then are told the
    # mentor is busy — instead of stacking up behind a slow one, which is what
    # makes the whole app feel frozen.
    ai_max_concurrent: int = 1
    ai_queue_wait_seconds: float = 10.0

    # CORS
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
    ]

    # GitHub OAuth
    github_client_id: str = ""
    github_client_secret: str = ""
    github_oauth_callback: str = (
        "http://localhost:8020/api/v1/auth/github/callback"
    )
    github_org: str = "sojip-projects"

    # Frontend URL for post-OAuth redirects
    frontend_url: str = "http://localhost:3001"

    # "Continue with Sojip Skillpath": one account for both sites. Skillpath
    # (www.sojip.tech) is the sign-in provider and confirms email addresses;
    # Studio trusts only addresses it says are confirmed. On only when
    # SKILLPATH_SSO_URL and SKILLPATH_CLIENT_SECRET are set; the secret is
    # Skillpath's SSO_STUDIO_SECRET. People who sign in this way join
    # SKILLPATH_SSO_TENANT (an open-registration institution) as students.
    skillpath_sso_url: str = ""
    skillpath_client_id: str = "studio"
    skillpath_client_secret: str = ""
    skillpath_sso_tenant: str = "sojip"

    # Token encryption
    token_encryption_key: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


class UnsafeProductionConfig(RuntimeError):
    """Raised at startup when environment=production but a setting is
    still at its (deliberately insecure) local-dev default. This is a
    hard failure on purpose: a silently-running, misconfigured
    production server is worse than one that won't boot at all — a
    crash on deploy gets noticed immediately; a leaked JWT secret or a
    CORS-blocked frontend gets noticed only after something's already
    gone wrong, or after a customer files a support ticket.
    """


_DEV_SECRET_KEY = "dev-secret-key-change-in-production"
_MIN_SECRET_KEY_LENGTH = 32


def _validate_production_settings(s: Settings) -> None:
    if s.environment != "production":
        return

    errors: list[str] = []

    if s.secret_key == _DEV_SECRET_KEY:
        errors.append(
            "SECRET_KEY is still the development default. Generate a real "
            "one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\" "
            "and set it via the SECRET_KEY environment variable."
        )
    elif len(s.secret_key) < _MIN_SECRET_KEY_LENGTH:
        errors.append(
            f"SECRET_KEY is only {len(s.secret_key)} characters — too short to "
            f"resist brute-forcing. Use at least {_MIN_SECRET_KEY_LENGTH}."
        )

    non_local_origins = [
        o for o in s.cors_origins
        if "localhost" not in o and "127.0.0.1" not in o
    ]
    if not non_local_origins:
        errors.append(
            "CORS_ORIGINS only contains localhost entries, but ENVIRONMENT=production. "
            "Every request from your real frontend domain will be blocked by the "
            "browser. Set CORS_ORIGINS to include your actual production origin(s), "
            "e.g. CORS_ORIGINS='[\"https://sojip.com\"]'."
        )

    for name, value in (("FRONTEND_URL", s.frontend_url), ("API_BASE_URL", s.api_base_url)):
        if "localhost" in value or "127.0.0.1" in value:
            errors.append(
                f"{name} is still {value}, but ENVIRONMENT=production. Password-reset "
                "links, avatars and downloads are built from it and would point at "
                "your own machine. Set it to the public https:// address."
            )

    if not s.smtp_host:
        # Not fatal (you may launch before choosing a provider) but loud: with
        # no SMTP host, "forgot password" silently sends nothing.
        logging.getLogger("sojip.config").error(
            "SMTP_HOST is not set in production: password-reset emails will NOT be sent."
        )

    if s.rate_limit_enabled and s.trusted_proxy_hops == 0:
        # Not fatal (serving directly with no proxy is legitimate), but if a
        # proxy IS in front, every user looks like it and shares one limit.
        logging.getLogger("sojip.config").warning(
            "TRUSTED_PROXY_HOPS=0 in production: sign-in throttling uses the socket "
            "address. If a reverse proxy (Caddy/nginx) sits in front of this API, set "
            "TRUSTED_PROXY_HOPS=1 or all users will share a single rate limit."
        )

    if errors:
        raise UnsafeProductionConfig(
            "Refusing to start with ENVIRONMENT=production and unsafe settings:\n"
            + "\n".join(f"  - {e}" for e in errors)
        )


_validate_production_settings(settings)
