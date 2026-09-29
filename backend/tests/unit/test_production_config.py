"""The startup guard that refuses to boot a production server with unsafe settings."""
import logging

import pytest

from app.config import Settings, UnsafeProductionConfig, _validate_production_settings

GOOD = dict(
    environment="production",
    secret_key="x" * 48,
    cors_origins=["https://sojip.com"],
    frontend_url="https://sojip.com",
    api_base_url="https://api.sojip.com",
    smtp_host="smtp.example-provider.com",
    trusted_proxy_hops=1,
)


def _settings(**overrides) -> Settings:
    return Settings(**{**GOOD, **overrides})


def test_a_correct_production_config_starts():
    _validate_production_settings(_settings())


def test_development_is_never_blocked():
    _validate_production_settings(Settings(environment="development"))


def test_the_development_secret_key_is_refused():
    with pytest.raises(UnsafeProductionConfig, match="SECRET_KEY is still the development default"):
        _validate_production_settings(_settings(secret_key="dev-secret-key-change-in-production"))


def test_a_short_secret_key_is_refused():
    with pytest.raises(UnsafeProductionConfig, match="too short"):
        _validate_production_settings(_settings(secret_key="short"))


def test_localhost_only_cors_is_refused():
    with pytest.raises(UnsafeProductionConfig, match="CORS_ORIGINS only contains localhost"):
        _validate_production_settings(_settings(cors_origins=["http://localhost:3001"]))


def test_every_problem_is_reported_at_once():
    with pytest.raises(UnsafeProductionConfig) as e:
        _validate_production_settings(
            _settings(secret_key="short", cors_origins=["http://localhost:3001"]))
    assert "too short" in str(e.value) and "CORS_ORIGINS" in str(e.value)


def test_running_without_a_trusted_proxy_warns_but_still_starts(caplog):
    with caplog.at_level(logging.WARNING, logger="sojip.config"):
        _validate_production_settings(_settings(trusted_proxy_hops=0))
    assert "TRUSTED_PROXY_HOPS=0" in caplog.text


def test_no_warning_when_a_proxy_is_declared_or_throttling_is_off(caplog):
    with caplog.at_level(logging.WARNING, logger="sojip.config"):
        _validate_production_settings(_settings(trusted_proxy_hops=1))
        _validate_production_settings(_settings(trusted_proxy_hops=0, rate_limit_enabled=False))
    assert "TRUSTED_PROXY_HOPS" not in caplog.text


@pytest.mark.parametrize("field,label", [("frontend_url", "FRONTEND_URL"), ("api_base_url", "API_BASE_URL")])
@pytest.mark.parametrize("bad", ["http://localhost:3001", "http://127.0.0.1:8020"])
def test_localhost_public_urls_are_refused_because_they_would_break_emailed_links(field, label, bad):
    """Reset links are built from FRONTEND_URL: left as localhost, every emailed
    link would point at the reader's own machine."""
    with pytest.raises(UnsafeProductionConfig, match=label):
        _validate_production_settings(_settings(**{field: bad}))


def test_missing_smtp_is_a_loud_error_but_does_not_stop_the_server(caplog):
    with caplog.at_level(logging.ERROR, logger="sojip.config"):
        _validate_production_settings(_settings(smtp_host=""))
    assert "SMTP_HOST is not set" in caplog.text and "will NOT be sent" in caplog.text


def test_no_smtp_complaint_when_it_is_configured(caplog):
    with caplog.at_level(logging.ERROR, logger="sojip.config"):
        _validate_production_settings(_settings())
    assert "SMTP_HOST" not in caplog.text
