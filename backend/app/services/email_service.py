"""
Sending email.

Every message the app sends goes through `send_email()`. It talks SMTP, which
every provider (Resend, Brevo, Postmark, Amazon SES, Mailgun, Gmail…) offers,
so nothing here is tied to one vendor.

Properties that matter (each has a test):

* It NEVER raises to its caller. A mail outage must not turn "forgot my
  password" into an error page — that would also reveal whether the account
  exists. It returns True/False and logs.
* TLS certificates are VERIFIED, and STARTTLS is REQUIRED when configured: if
  the server doesn't offer it the send fails rather than quietly continuing in
  plaintext.
* Credentials are refused over an unencrypted connection.
* A recipient or subject containing a line break (header injection) is refused.
* Secrets are never logged. Outside development, a failed or unconfigured send
  logs THAT it failed, never the message — a reset link in a log file is a
  password-reset link for anyone who can read the log.
* A slow or silent mail server can't hang a request: everything has a timeout.
"""
import asyncio
import html
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid, parseaddr

from app.config import settings

logger = logging.getLogger("sojip.email")

BRAND = "#a84a2e"


def _mask(address: str) -> str:
    local, _, domain = address.partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"


def _has_line_break(*values: str) -> bool:
    return any("\r" in v or "\n" in v for v in values)


def _build(to: str, subject: str, text: str, html_body: str | None) -> EmailMessage:
    msg = EmailMessage()
    name, addr = parseaddr(settings.smtp_from)
    msg["From"] = formataddr((name, addr))
    msg["To"] = to
    msg["Subject"] = subject
    msg["Date"] = formatdate(usegmt=True)  # some providers reject or spam-flag mail without one
    msg["Message-ID"] = make_msgid(domain=addr.rpartition("@")[2] or None)
    msg.set_content(text)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    return msg


def _deliver(msg: EmailMessage) -> None:
    """Blocking SMTP conversation; run in a thread."""
    security = settings.smtp_security.lower()
    host, port, timeout = settings.smtp_host, settings.smtp_port, settings.smtp_timeout_seconds

    if security == "ssl":
        server: smtplib.SMTP = smtplib.SMTP_SSL(
            host, port, timeout=timeout, context=ssl.create_default_context()
        )
    else:
        server = smtplib.SMTP(host, port, timeout=timeout)
    with server:
        server.ehlo()
        if security == "starttls":
            # Raises if the server doesn't offer STARTTLS: no silent downgrade.
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(msg)


async def send_email(to: str, subject: str, text: str, html_body: str | None = None) -> bool:
    """Send one message. Returns True if the mail server accepted it.
    Never raises."""
    if _has_line_break(to, subject):
        logger.error("refusing to send email: recipient or subject contains a line break")
        return False

    if not settings.smtp_host:
        if settings.environment == "development":
            # Development convenience: see the message (and any link in it) in the log.
            logger.info(
                "EMAIL (SMTP_HOST unset — logging only)\n"
                "  To:      %s\n  Subject: %s\n  ---\n%s\n  ---",
                to, subject, text,
            )
        else:
            logger.error(
                "email is not configured (SMTP_HOST unset): message to %s was NOT sent", _mask(to)
            )
        return False

    security = settings.smtp_security.lower()
    if security not in ("starttls", "ssl", "none"):
        logger.error("SMTP_SECURITY must be starttls, ssl or none — message NOT sent")
        return False
    if security == "none" and settings.smtp_username:
        logger.error(
            "refusing to send SMTP credentials over an unencrypted connection "
            "(SMTP_SECURITY=none) — message NOT sent"
        )
        return False

    try:
        msg = _build(to, subject, text, html_body)
        await asyncio.wait_for(
            asyncio.to_thread(_deliver, msg), timeout=settings.smtp_timeout_seconds * 3
        )
        logger.info("email sent to %s (%s)", _mask(to), subject)
        return True
    except Exception as e:  # noqa: BLE001 — a mail failure must never break the caller
        # Class name only: server replies can echo addresses or credentials.
        logger.error("email to %s FAILED (%s)", _mask(to), type(e).__name__)
        return False


# ─── Messages ────────────────────────────────────────────

def _button(url: str, label: str) -> str:
    return (
        f'<a href="{html.escape(url, quote=True)}" style="display:inline-block;'
        f"background:{BRAND};color:#ffffff;text-decoration:none;font-weight:600;"
        f'padding:12px 22px;border-radius:8px">{html.escape(label)}</a>'
    )


async def send_password_reset_email(to: str, reset_link: str) -> bool:
    from app.services.password_reset import RESET_TOKEN_TTL

    minutes = int(RESET_TOKEN_TTL.total_seconds() // 60)
    expiry = f"{minutes // 60} hour" if minutes == 60 else f"{minutes} minutes"

    text = (
        "Someone asked to reset the password for your SOJIP account.\n\n"
        f"Choose a new password: {reset_link}\n\n"
        f"This link works once and expires in {expiry}. If you didn't ask for this, "
        "ignore this email — your password hasn't changed."
    )
    html_body = (
        '<div style="font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;'
        'max-width:480px;margin:0 auto;padding:24px;color:#0f172a">'
        '<p style="font-size:22px;font-weight:700;margin:0 0 16px">'
        f'SOJIP<span style="color:{BRAND}">.</span></p>'
        "<p>Someone asked to reset the password for your SOJIP account.</p>"
        f'<p style="margin:24px 0">{_button(reset_link, "Choose a new password")}</p>'
        f'<p style="font-size:13px;color:#475569">This link works once and expires in {expiry}. '
        "If you didn't ask for this, ignore this email — your password hasn't changed.</p>"
        '<p style="font-size:12px;color:#94a3b8;word-break:break-all">'
        f"Button not working? Paste this into your browser:<br>{html.escape(reset_link)}</p>"
        "</div>"
    )
    return await send_email(to, "Reset your SOJIP password", text, html_body)


async def send_email_change_confirmation(to: str, link: str) -> bool:
    text = (
        "Someone asked to use this address for a SOJIP account.\n\n"
        f"Confirm the change: {link}\n\n"
        "This link works once and expires in 1 hour. Until you follow it, nothing changes. "
        "If you didn't ask for this, ignore this email."
    )
    html_body = (
        '<div style="font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;'
        'max-width:480px;margin:0 auto;padding:24px;color:#0f172a">'
        '<p style="font-size:22px;font-weight:700;margin:0 0 16px">'
        f'SOJIP<span style="color:{BRAND}">.</span></p>'
        "<p>Someone asked to use this address for a SOJIP account.</p>"
        f'<p style="margin:24px 0">{_button(link, "Confirm this email address")}</p>'
        '<p style="font-size:13px;color:#475569">This link works once and expires in 1 hour. '
        "Until you follow it, nothing changes. If you didn't ask for this, ignore this email.</p>"
        '<p style="font-size:12px;color:#94a3b8;word-break:break-all">'
        f"Button not working? Paste this into your browser:<br>{html.escape(link)}</p>"
        "</div>"
    )
    return await send_email(to, "Confirm your new SOJIP email address", text, html_body)


async def send_email_changed_notice(old_address: str, new_address: str) -> bool:
    """Tell the OLD address the account has moved — the person who can reverse
    a hostile change is whoever still reads that mailbox."""
    where = (
        f"contact {settings.support_email}" if settings.support_email
        else "contact your institution's administrator"
    )
    text = (
        f"The email address on your SOJIP account was changed to {_mask(new_address)}.\n\n"
        f"If that was you, there's nothing to do. If it wasn't, {where} straight away — "
        "someone may have access to your account."
    )
    return await send_email(old_address, "Your SOJIP email address was changed", text)
