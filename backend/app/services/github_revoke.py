"""Ask GitHub to revoke a person's authorization of SOJIP.

Deleting our stored copy of a GitHub token is not enough: the token stays
valid on GitHub's side, with the broad `repo workflow` scope we request, until
the grant is revoked. So when someone disconnects GitHub or deletes their
account we also ask GitHub to revoke it.

Best effort by design — GitHub being unreachable must never stop a person
deleting their account. It returns False (and logs) instead of raising, and
the caller tells the user honestly if it didn't work so they can revoke it
themselves at https://github.com/settings/applications.
"""
import logging

import httpx

from app.config import settings
from app.core.token_crypto import TokenCryptoError, decrypt_token

logger = logging.getLogger("sojip.github")

REVOKE_URL = "https://api.github.com/applications/{client_id}/grant"


async def revoke_github_grant(
    encrypted_token: str | None, *, transport: httpx.AsyncBaseTransport | None = None
) -> bool:
    """True if GitHub confirmed the grant is gone. `transport` is for tests."""
    if not encrypted_token:
        return True  # nothing was ever stored, so nothing to revoke
    if not (settings.github_client_id and settings.github_client_secret):
        logger.warning("cannot revoke GitHub grant: GITHUB_CLIENT_ID/SECRET not configured")
        return False
    try:
        token = decrypt_token(encrypted_token)
        async with httpx.AsyncClient(timeout=8, transport=transport) as client:
            resp = await client.request(
                "DELETE",
                REVOKE_URL.format(client_id=settings.github_client_id),
                auth=(settings.github_client_id, settings.github_client_secret),
                headers={"Accept": "application/vnd.github+json"},
                json={"access_token": token},
            )
        # 204 = revoked. 404 = GitHub no longer has that grant — same outcome.
        ok = resp.status_code in (204, 404)
        if not ok:
            logger.warning("GitHub grant revocation refused (HTTP %s)", resp.status_code)
        return ok
    except (httpx.HTTPError, TokenCryptoError) as e:
        logger.warning("GitHub grant revocation failed (%s)", type(e).__name__)
        return False
