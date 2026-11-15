"""
Is this URL safe for the SERVER to fetch?

The deployment health check fetches an address a student typed in. Without a
check, that address could be one only this server can reach — the database,
Redis, the AI model, another container, the hosting provider's metadata
service — and the result (status code, error text) is shown back to the
student, which turns the health check into a way of exploring the private
network from the outside.

So the server only ever fetches public http(s) addresses:

  * scheme must be http or https (any port — student projects often run
    on :3000 or :8000);
  * no username/password in the URL;
  * the hostname must resolve, and EVERY address it resolves to must be a
    public internet address (not loopback, private, link-local, reserved…);
  * redirects are followed by hand, a few at most, re-checking each hop — a
    public address that redirects to http://redis:6379/ is refused.

Residual risk, accepted: the name is resolved here and again by the HTTP
client a moment later, so a hostile DNS server could answer differently the
second time ("DNS rebinding"). Closing that fully means connecting to the
checked IP directly; add that if the health check ever returns response
bodies. Today it returns only a status code.
"""
import asyncio
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

import httpx

ALLOWED_SCHEMES = {"http": 80, "https": 443}
MAX_REDIRECTS = 3

BLOCKED_MESSAGE = (
    "Only public http(s) addresses can be checked (not localhost or private "
    "network addresses)."
)


class UnsafeUrlError(ValueError):
    """The URL must not be fetched by the server."""


def _is_public_ip(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    # An IPv4 address wrapped in IPv6 (::ffff:10.0.0.1) is judged as the IPv4.
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return ip.is_global and not ip.is_multicast


async def _resolve(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as e:
        raise UnsafeUrlError(f"Could not find the address '{host}'.") from e
    return [info[4][0] for info in infos]


async def ensure_public_url(url: str) -> None:
    """Raise UnsafeUrlError unless `url` is a public http(s) address."""
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError as e:
        raise UnsafeUrlError(BLOCKED_MESSAGE) from e

    scheme = (parts.scheme or "").lower()
    if scheme not in ALLOWED_SCHEMES:
        raise UnsafeUrlError(BLOCKED_MESSAGE)
    if parts.username is not None or parts.password is not None:
        raise UnsafeUrlError(BLOCKED_MESSAGE)
    host = parts.hostname
    if not host:
        raise UnsafeUrlError(BLOCKED_MESSAGE)
    if port is None:
        port = ALLOWED_SCHEMES[scheme]

    addresses = await _resolve(host, port)
    if not addresses or not all(_is_public_ip(a) for a in addresses):
        raise UnsafeUrlError(BLOCKED_MESSAGE)


async def safe_get(url: str, *, timeout: float = 10.0) -> httpx.Response:
    """GET a public URL, following a few redirects and re-checking each hop.

    Raises UnsafeUrlError if the URL, or anywhere it redirects to, is not a
    public address; httpx errors (timeouts, connection failures) pass through.
    """
    await ensure_public_url(url)  # before any connection is even prepared
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        for _ in range(MAX_REDIRECTS + 1):
            response = await client.get(url)
            location = response.headers.get("location")
            if not (response.is_redirect and location):
                return response
            url = urljoin(url, location)
            await ensure_public_url(url)
    raise UnsafeUrlError(f"Too many redirects (more than {MAX_REDIRECTS}).")
