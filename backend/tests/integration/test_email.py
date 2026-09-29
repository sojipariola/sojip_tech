"""
Integration tests — outgoing email.

A fake SMTP server (tests/integration/_fake_smtp.py) speaks real STARTTLS and
implicit TLS with a real certificate, so these check behaviour that matters:
is the connection encrypted, is the certificate verified, were credentials
sent, and what did the server actually receive.
"""
import json
import logging
import re
import time

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints import auth as auth_endpoints
from app.config import settings
from app.main import app
from app.services.email_service import send_email, send_password_reset_email
from tests.integration._fake_smtp import FakeSMTP, make_self_signed_cert
from tests.integration._helpers import API, PASSWORD
from tests.integration._helpers import use_smtp as use

pytestmark = pytest.mark.integration

FORGOT = f"{API}/auth/forgot-password"


@pytest.fixture(scope="module")
def tls_cert(tmp_path_factory):
    return make_self_signed_cert(tmp_path_factory.mktemp("smtp"))


def trust(monkeypatch, cert_pair):
    monkeypatch.setenv("SSL_CERT_FILE", cert_pair[0])


def distrust(monkeypatch):
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)


# ─── the whole feature, end to end ───────────────────────

async def test_forgot_password_emails_a_link_that_really_resets_the_password(
    client, world, smtp, monkeypatch
):
    server = await smtp()
    use(monkeypatch, server)

    r = await client.post(FORGOT, json={"tenant_slug": "school-b", "email": "student@b.edu"})
    assert r.status_code == 200
    assert len(server.delivered) == 1
    mail = server.delivered[0].message
    assert mail["To"] == "student@b.edu"
    assert mail["Subject"] == "Reset your SOJIP password"
    assert "no-reply@sojip.com" in mail["From"]

    text = mail.get_body(("plain",)).get_content()
    page = mail.get_body(("html",)).get_content()
    assert settings.frontend_url + "/reset-password?token=" in text
    assert "expires in 1 hour" in text and "ignore this email" in text
    token = re.search(r"token=([\w-]+)", text).group(1)
    assert token in page, "the button and the plain text must carry the same link"

    reset = await client.post(f"{API}/auth/reset-password",
                              json={"token": token, "new_password": "Brand-New-Pass-1"})
    assert reset.status_code == 200

    async def login(password):
        return await client.post(f"{API}/auth/login", json={
            "tenant_slug": "school-b", "email": "student@b.edu", "password": password})

    assert (await login("Brand-New-Pass-1")).status_code == 200
    assert (await login(PASSWORD)).status_code == 401


async def test_an_unknown_account_gets_the_same_answer_and_no_email(client, world, smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server)
    real = await client.post(FORGOT, json={"tenant_slug": "school-b", "email": "student@b.edu"})
    ghost = await client.post(FORGOT, json={"tenant_slug": "school-b", "email": "nobody@b.edu"})
    assert real.status_code == ghost.status_code == 200
    assert real.json() == ghost.json()
    assert [d.message["To"] for d in server.delivered] == ["student@b.edu"]


async def test_the_token_is_committed_before_the_email_can_go_out(client, world, monkeypatch):
    order: list[str] = []
    real_commit = AsyncSession.commit

    async def spy_commit(self):
        order.append("commit")
        return await real_commit(self)

    async def spy_send(to, link):
        order.append("send")
        return True

    monkeypatch.setattr(AsyncSession, "commit", spy_commit)
    monkeypatch.setattr(auth_endpoints, "send_password_reset_email", spy_send)
    await client.post(FORGOT, json={"tenant_slug": "school-b", "email": "student@b.edu"})
    assert order.index("commit") < order.index("send")


# ─── answering in the same time whether or not the account exists ───

async def _timed_post(path: str, body: dict) -> tuple[int, float, float]:
    """POST straight to the ASGI app, returning (status, seconds until the
    response was complete, seconds until the app finished — background tasks
    included). httpx hides the difference because it waits for the app."""
    payload = json.dumps(body).encode()
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST",
        "scheme": "http", "path": path, "raw_path": path.encode(), "query_string": b"",
        "headers": [(b"content-type", b"application/json"),
                    (b"content-length", str(len(payload)).encode())],
        "client": ("10.9.9.9", 1), "server": ("t", 80),
    }
    given = False

    async def receive():
        nonlocal given
        if not given:
            given = True
            return {"type": "http.request", "body": payload, "more_body": False}
        return {"type": "http.disconnect"}

    status, done_at = 0, 0.0
    t0 = time.perf_counter()

    async def send(message):
        nonlocal status, done_at
        if message["type"] == "http.response.start":
            status = message["status"]
        elif message["type"] == "http.response.body" and not message.get("more_body"):
            done_at = time.perf_counter() - t0

    await app(scope, receive, send)
    return status, done_at, time.perf_counter() - t0


async def test_a_slow_mail_server_does_not_let_you_tell_which_accounts_exist(
    client, world, smtp, monkeypatch
):
    server = await smtp(delay=0.3)               # every SMTP reply takes 300 ms
    use(monkeypatch, server, timeout=30)

    s1, real_done, real_total = await _timed_post(
        FORGOT, {"tenant_slug": "school-b", "email": "student@b.edu"})
    s2, ghost_done, _ = await _timed_post(
        FORGOT, {"tenant_slug": "school-b", "email": "nobody@b.edu"})

    assert s1 == s2 == 200
    assert real_total > 1.0, "the email really was slow to send…"
    assert real_done < 0.5, "…but the response must not wait for it"
    assert abs(real_done - ghost_done) < 0.3, "so real and missing accounts answer alike"
    assert len(server.delivered) == 1


# ─── when mail can't be sent ─────────────────────────────

async def test_a_mail_outage_changes_nothing_for_the_user_and_leaks_no_link(
    client, world, monkeypatch, caplog
):
    monkeypatch.setattr(settings, "smtp_host", "localhost")
    monkeypatch.setattr(settings, "smtp_port", 1)                 # nothing listens here
    monkeypatch.setattr(settings, "smtp_security", "none")
    monkeypatch.setattr(settings, "smtp_username", "")
    seen: dict[str, str] = {}
    real_send = auth_endpoints.send_password_reset_email

    async def spy(to, link):
        seen["link"] = link
        return await real_send(to, link)

    monkeypatch.setattr(auth_endpoints, "send_password_reset_email", spy)
    with caplog.at_level(logging.INFO, logger="sojip.email"):
        r = await client.post(FORGOT, json={"tenant_slug": "school-b", "email": "student@b.edu"})

    assert r.status_code == 200 and "reset link" in r.json()["message"].lower()
    assert "FAILED" in caplog.text
    token = seen["link"].split("token=")[1]
    assert token not in caplog.text and seen["link"] not in caplog.text, "a link in a log is an account takeover"


async def test_unconfigured_email_is_loud_in_production_and_never_logs_the_message(monkeypatch, caplog):
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "environment", "production")
    with caplog.at_level(logging.INFO, logger="sojip.email"):
        sent = await send_email("student@b.edu", "Subject", "SECRET-RESET-LINK-123")
    assert sent is False
    assert "NOT sent" in caplog.text and "SECRET-RESET-LINK-123" not in caplog.text


async def test_in_development_the_message_is_logged_so_you_can_click_the_link(monkeypatch, caplog):
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "environment", "development")
    with caplog.at_level(logging.INFO, logger="sojip.email"):
        await send_email("student@b.edu", "Subject", "DEV-LINK-123")
    assert "DEV-LINK-123" in caplog.text


async def test_a_silent_mail_server_cannot_hang_the_caller(smtp, monkeypatch):
    server = await smtp(silent=True)
    use(monkeypatch, server, timeout=1)
    t0 = time.perf_counter()
    assert await send_email("a@b.edu", "s", "b") is False
    assert time.perf_counter() - t0 < 4


# ─── encryption and certificates ─────────────────────────

async def test_starttls_encrypts_the_connection_and_only_then_sends_credentials(
    smtp, tls_cert, monkeypatch
):
    server = await smtp(cert=tls_cert)
    use(monkeypatch, server, security="starttls", username="apikey", password="s3cret")
    trust(monkeypatch, tls_cert)
    assert await send_email("a@b.edu", "s", "b") is True
    delivered = server.delivered[0]
    assert delivered.encrypted is True
    assert delivered.credentials == ("apikey", "s3cret")


async def test_an_untrusted_certificate_is_rejected_and_credentials_are_never_sent(
    smtp, tls_cert, monkeypatch
):
    """The point of TLS: without verifying the certificate, anyone in the
    middle could read the password and the reset link."""
    server = await smtp(cert=tls_cert)
    use(monkeypatch, server, security="starttls", username="apikey", password="s3cret")
    distrust(monkeypatch)
    assert await send_email("a@b.edu", "s", "b") is False
    assert server.delivered == [] and server.auth_attempts == 0


async def test_a_server_that_does_not_offer_starttls_is_never_used_in_plaintext(smtp, monkeypatch):
    server = await smtp(cert=None)                 # offers no STARTTLS
    use(monkeypatch, server, security="starttls", username="apikey", password="s3cret")
    assert await send_email("a@b.edu", "s", "b") is False
    assert server.delivered == [] and server.auth_attempts == 0, "no silent downgrade"


async def test_implicit_tls_port_465_style(smtp, tls_cert, monkeypatch):
    server = await smtp(cert=tls_cert, implicit_tls=True)
    use(monkeypatch, server, security="ssl", username="apikey", password="s3cret")
    trust(monkeypatch, tls_cert)
    assert await send_email("a@b.edu", "s", "b") is True
    assert server.delivered[0].encrypted is True


async def test_implicit_tls_also_rejects_an_untrusted_certificate(smtp, tls_cert, monkeypatch):
    server = await smtp(cert=tls_cert, implicit_tls=True)
    use(monkeypatch, server, security="ssl")
    distrust(monkeypatch)
    assert await send_email("a@b.edu", "s", "b") is False
    assert server.delivered == []


async def test_credentials_are_refused_over_an_unencrypted_connection(smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server, security="none", username="apikey", password="s3cret")
    assert await send_email("a@b.edu", "s", "b") is False
    assert server.connections == 0, "must not even connect"


async def test_plain_smtp_without_credentials_works_for_a_local_mail_catcher(smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server, security="none")
    assert await send_email("a@b.edu", "s", "b") is True
    assert server.delivered[0].encrypted is False and server.delivered[0].credentials is None


async def test_a_mistyped_security_setting_is_refused_not_guessed(smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server, security="tls-please")
    assert await send_email("a@b.edu", "s", "b") is False
    assert server.connections == 0


# ─── what goes in the message ────────────────────────────

@pytest.mark.parametrize("to,subject", [
    ("a@b.edu\r\nBcc: evil@x.io", "Hello"),
    ("a@b.edu", "Hello\r\nBcc: evil@x.io"),
    ("a@b.edu\nBcc: evil@x.io", "Hello"),
])
async def test_header_injection_is_refused(smtp, monkeypatch, caplog, to, subject):
    """Python's email library also rejects newlines in headers, so the message
    would fail either way — this pins OUR check, which must not depend on a
    library policy that someone could later loosen."""
    server = await smtp()
    use(monkeypatch, server)
    with caplog.at_level(logging.ERROR, logger="sojip.email"):
        assert await send_email(to, subject, "body") is False
    assert server.connections == 0
    assert "contains a line break" in caplog.text


async def test_messages_are_well_formed_and_handle_non_ascii(smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server)
    assert await send_email("a@b.edu", "Réinitialisation ✓", "Bonjour — café", "<p>café</p>")
    mail = server.delivered[0].message
    assert mail["Subject"] == "Réinitialisation ✓"
    assert mail.get_body(("plain",)).get_content().startswith("Bonjour — café")
    assert mail["Date"], "providers reject or spam-flag mail without a Date"
    assert mail["Message-ID"].endswith("@sojip.com>")


async def test_the_link_is_escaped_in_the_html_and_left_alone_in_the_text(smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server)
    link = "https://sojip.com/reset-password?token=abc&next=<x>"
    assert await send_password_reset_email("a@b.edu", link)
    mail = server.delivered[0].message
    assert link in mail.get_body(("plain",)).get_content()
    page = mail.get_body(("html",)).get_content()
    assert "&amp;next=&lt;x&gt;" in page and "<x>" not in page

