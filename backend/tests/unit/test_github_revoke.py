"""Revoking a person's GitHub authorization when they disconnect or delete their account."""
import base64
import json

import httpx
import pytest
from cryptography.fernet import Fernet

from app.config import settings
from app.core.token_crypto import encrypt_token
from app.services.github_revoke import revoke_github_grant


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setattr(settings, "token_encryption_key", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "github_client_id", "client-abc")
    monkeypatch.setattr(settings, "github_client_secret", "secret-xyz")


def _transport(status_code=204, capture=None, boom=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if boom:
            raise boom
        if capture is not None:
            capture.append(request)
        return httpx.Response(status_code)
    return httpx.MockTransport(handler)


async def test_it_asks_github_to_revoke_exactly_this_token_as_this_app():
    seen: list[httpx.Request] = []
    ok = await revoke_github_grant(encrypt_token("gho_realtoken123"), transport=_transport(204, seen))
    assert ok is True
    req = seen[0]
    assert req.method == "DELETE"
    assert str(req.url) == "https://api.github.com/applications/client-abc/grant"
    assert json.loads(req.content) == {"access_token": "gho_realtoken123"}
    assert req.headers["authorization"] == "Basic " + base64.b64encode(b"client-abc:secret-xyz").decode()


@pytest.mark.parametrize("code,expected", [(204, True), (404, True), (401, False), (403, False), (500, False)])
async def test_only_a_confirmed_or_already_gone_grant_counts_as_revoked(code, expected):
    assert await revoke_github_grant(encrypt_token("t"), transport=_transport(code)) is expected


async def test_github_being_unreachable_is_reported_not_raised():
    assert await revoke_github_grant(encrypt_token("t"), transport=_transport(boom=httpx.ConnectError("down"))) is False
    assert await revoke_github_grant(encrypt_token("t"), transport=_transport(boom=httpx.ReadTimeout("slow"))) is False


async def test_nothing_stored_means_nothing_to_revoke():
    assert await revoke_github_grant(None) is True


async def test_without_the_apps_credentials_it_cannot_revoke_and_says_so(monkeypatch):
    monkeypatch.setattr(settings, "github_client_secret", "")
    seen: list[httpx.Request] = []
    assert await revoke_github_grant(encrypt_token("t"), transport=_transport(204, seen)) is False
    assert seen == [], "must not call GitHub without credentials"


async def test_a_token_that_cannot_be_decrypted_is_reported_not_raised(monkeypatch):
    stored = encrypt_token("t")
    monkeypatch.setattr(settings, "token_encryption_key", Fernet.generate_key().decode())  # key rotated
    assert await revoke_github_grant(stored, transport=_transport(204)) is False
