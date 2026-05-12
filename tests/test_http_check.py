"""Tests du module HTTP check — avec respx pour mocker les requêtes."""
import pytest
import respx
import httpx
from unittest.mock import patch, AsyncMock

import src.website_check.http_check as http_check_module
from src.website_check.http_check import http_check, _base_url
from src.website_check.rate_limiter import InMemoryRateLimiter

# Désactive les backoffs réels dans tous les tests de ce fichier
pytestmark = pytest.mark.usefixtures("_zero_backoff")


@pytest.fixture(autouse=True)
def _zero_backoff(monkeypatch):
    """Remplace les délais de backoff par zéro pour que les tests soient instantanés."""
    monkeypatch.setattr(http_check_module, "BACKOFF_DELAYS", [0, 0, 0])


class TestBaseUrl:
    def test_https(self):
        assert _base_url("https://example.com/path") == "https://example.com"

    def test_http(self):
        assert _base_url("http://www.foo.fr/bar/baz") == "http://www.foo.fr"

    def test_with_port(self):
        assert _base_url("https://example.com:8080/page") == "https://example.com:8080"


class TestRateLimiter:
    @pytest.mark.asyncio
    async def test_acquire_does_not_block_first_call(self):
        import time
        limiter = InMemoryRateLimiter(rate_seconds=5.0)
        t0 = time.monotonic()
        await limiter.acquire("example.com")
        elapsed = time.monotonic() - t0
        assert elapsed < 0.1  # premier appel immédiat

    @pytest.mark.asyncio
    async def test_different_hosts_independent(self):
        """Deux hôtes différents ne se bloquent pas mutuellement."""
        import asyncio, time
        limiter = InMemoryRateLimiter(rate_seconds=10.0)
        await limiter.acquire("host-a.com")
        t0 = time.monotonic()
        await limiter.acquire("host-b.com")
        assert time.monotonic() - t0 < 0.1


class TestHTTPCheck:
    @respx.mock
    @pytest.mark.asyncio
    async def test_successful_200(self):
        html = "<html><head><title>Mon salon</title></head><body>" + "x" * 3000 + "</body></html>"
        respx.get("https://example.com/robots.txt").mock(return_value=httpx.Response(404))
        respx.get("https://example.com").mock(return_value=httpx.Response(200, text=html))

        result = await http_check("https://example.com")

        assert result.success is True
        assert result.status_code == 200
        assert result.html is not None
        assert len(result.html) > 0

    @respx.mock
    @pytest.mark.asyncio
    async def test_404_returns_http_error(self):
        respx.get("https://gone.example.com/robots.txt").mock(return_value=httpx.Response(404))
        respx.get("https://gone.example.com").mock(return_value=httpx.Response(404, text="Not found"))

        result = await http_check("https://gone.example.com")

        assert result.success is False
        assert result.status_code == 404
        assert result.error == "HTTP_404"

    @respx.mock
    @pytest.mark.asyncio
    async def test_500_exhausts_retries(self):
        respx.get("https://broken.example.com/robots.txt").mock(return_value=httpx.Response(404))
        respx.get("https://broken.example.com").mock(return_value=httpx.Response(500, text="Error"))

        result = await http_check("https://broken.example.com")

        assert result.success is False
        assert result.status_code == 500

    @respx.mock
    @pytest.mark.asyncio
    async def test_robots_disallowed(self):
        robots_txt = "User-agent: *\nDisallow: /"
        respx.get("https://strict.example.com/robots.txt").mock(
            return_value=httpx.Response(200, text=robots_txt)
        )

        result = await http_check("https://strict.example.com")

        assert result.success is False
        assert result.skipped_by_robots is True

    @respx.mock
    @pytest.mark.asyncio
    async def test_robots_allowed(self):
        robots_txt = "User-agent: *\nDisallow: /admin"
        html = "<html><body>" + "content " * 500 + "</body></html>"
        respx.get("https://open.example.com/robots.txt").mock(
            return_value=httpx.Response(200, text=robots_txt)
        )
        respx.get("https://open.example.com").mock(return_value=httpx.Response(200, text=html))

        result = await http_check("https://open.example.com")

        assert result.success is True
        assert result.skipped_by_robots is False

    @respx.mock
    @pytest.mark.asyncio
    async def test_adds_scheme_if_missing(self):
        respx.get("https://noscheme.example.com/robots.txt").mock(return_value=httpx.Response(404))
        respx.get("https://noscheme.example.com").mock(
            return_value=httpx.Response(200, text="<html><body>" + "x" * 3000 + "</body></html>")
        )

        result = await http_check("noscheme.example.com")
        assert result.success is True

    @respx.mock
    @pytest.mark.asyncio
    async def test_empty_url(self):
        result = await http_check("")
        assert result.success is False
        assert result.error == "EMPTY_URL"

    @respx.mock
    @pytest.mark.asyncio
    async def test_tls_error(self):
        # httpx ne définit pas SSLError — les erreurs TLS arrivent via ConnectError
        respx.get("https://badssl.example.com/robots.txt").mock(return_value=httpx.Response(404))
        respx.get("https://badssl.example.com").mock(
            side_effect=httpx.ConnectError("SSL certificate verify failed")
        )

        result = await http_check("https://badssl.example.com")
        assert result.success is False
        assert result.tls_error is not None
        assert result.error is None  # classé TLS, pas CONNECTION_ERROR

    @respx.mock
    @pytest.mark.asyncio
    async def test_records_html_size(self):
        body = "x" * 5000
        respx.get("https://sized.example.com/robots.txt").mock(return_value=httpx.Response(404))
        respx.get("https://sized.example.com").mock(
            return_value=httpx.Response(200, content=body.encode())
        )

        result = await http_check("https://sized.example.com")
        assert result.html_size_bytes == 5000

    @respx.mock
    @pytest.mark.asyncio
    async def test_records_final_url_after_redirect(self):
        respx.get("https://redir.example.com/robots.txt").mock(return_value=httpx.Response(404))
        respx.get("https://redir.example.com").mock(
            return_value=httpx.Response(
                301,
                headers={"Location": "https://www.redir.example.com"},
            )
        )
        respx.get("https://www.redir.example.com/robots.txt").mock(return_value=httpx.Response(404))
        respx.get("https://www.redir.example.com").mock(
            return_value=httpx.Response(200, text="<html><body>" + "y" * 3000 + "</body></html>")
        )

        result = await http_check("https://redir.example.com")
        assert result.final_url is not None
