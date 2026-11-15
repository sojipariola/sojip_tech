"""The health check must never fetch an address inside our own network."""
import httpx
import pytest

from app.core import url_safety
from app.core.url_safety import UnsafeUrlError, ensure_public_url, safe_get

PUBLIC_IP = "93.184.216.34"


def _resolves_to(monkeypatch, mapping):
    async def fake_resolve(host, port):
        if host not in mapping:
            raise UnsafeUrlError(f"Could not find the address '{host}'.")
        return mapping[host]

    monkeypatch.setattr(url_safety, "_resolve", fake_resolve)


@pytest.mark.parametrize("url", [
    "http://localhost/",
    "http://127.0.0.1:8000/api/v1/health",
    "http://[::1]/",
    "http://10.0.0.5/",
    "http://172.17.0.1/",
    "http://192.168.1.1/",
    "http://169.254.169.254/latest/meta-data/",   # cloud metadata service
    "http://[::ffff:10.0.0.1]/",                  # IPv4 hidden inside IPv6
    "http://0.0.0.0/",
    "http://2130706433/",                         # 127.0.0.1 written as one number
    "ftp://example.com/",
    "file:///etc/passwd",
    "gopher://example.com/",
    "http://user:pass@example.com/",
    "http:///nohost",
    "not a url",
    "",
])
async def test_non_public_addresses_are_refused(url):
    with pytest.raises(UnsafeUrlError):
        await ensure_public_url(url)


@pytest.mark.parametrize("host", ["redis", "postgres", "ollama", "backend"])
async def test_names_that_resolve_to_private_addresses_are_refused(monkeypatch, host):
    """The compose service names — exactly what an attacker would try."""
    _resolves_to(monkeypatch, {host: ["172.18.0.4"]})
    with pytest.raises(UnsafeUrlError):
        await ensure_public_url(f"http://{host}:6379/")


async def test_a_name_with_one_private_address_among_public_ones_is_refused(monkeypatch):
    _resolves_to(monkeypatch, {"mixed.example": [PUBLIC_IP, "10.0.0.1"]})
    with pytest.raises(UnsafeUrlError):
        await ensure_public_url("https://mixed.example/")


@pytest.mark.parametrize("url", [
    "https://app.example/",
    "http://app.example:3000/health",
    "HTTPS://app.example/path?x=1",
])
async def test_public_addresses_are_allowed(monkeypatch, url):
    _resolves_to(monkeypatch, {"app.example": [PUBLIC_IP]})
    await ensure_public_url(url)  # does not raise


def _fake_http(monkeypatch, routes):
    """Serve `routes` ({url: httpx.Response}) instead of the network."""
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return routes[str(request.url)]

    real_client = httpx.AsyncClient

    def client(**kwargs):
        assert kwargs.get("follow_redirects") is False, "redirects must be followed by hand"
        return real_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(url_safety.httpx, "AsyncClient", client)
    return seen


async def test_a_redirect_into_the_private_network_is_refused(monkeypatch):
    _resolves_to(monkeypatch, {"app.example": [PUBLIC_IP], "redis": ["172.18.0.4"]})
    seen = _fake_http(monkeypatch, {
        "https://app.example/": httpx.Response(302, headers={"location": "http://redis:6379/"}),
    })
    with pytest.raises(UnsafeUrlError):
        await safe_get("https://app.example/")
    assert seen == ["https://app.example/"]  # the private address was never contacted


async def test_public_redirects_are_followed(monkeypatch):
    _resolves_to(monkeypatch, {"app.example": [PUBLIC_IP], "www.app.example": [PUBLIC_IP]})
    _fake_http(monkeypatch, {
        "http://app.example/": httpx.Response(301, headers={"location": "https://www.app.example/"}),
        "https://www.app.example/": httpx.Response(200),
    })
    response = await safe_get("http://app.example/")
    assert response.status_code == 200


async def test_endless_redirects_give_up(monkeypatch):
    _resolves_to(monkeypatch, {"app.example": [PUBLIC_IP]})
    _fake_http(monkeypatch, {
        "https://app.example/": httpx.Response(302, headers={"location": "/"}),
    })
    with pytest.raises(UnsafeUrlError, match="Too many redirects"):
        await safe_get("https://app.example/")
