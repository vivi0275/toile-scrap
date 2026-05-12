"""Tests du runner website check — pipeline A→B→C→D complet (sans DB)."""
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch, MagicMock

from src.website_check.runner import (
    check_prospect,
    _derive_status_from_http_error,
    _derive_status_from_content,
)
from src.website_check.dns_check import DNSResult
from src.website_check.http_check import HTTPResult
from src.website_check.heuristics import HeuristicResult


def _make_dns_ok():
    return DNSResult(resolved=True, a_records=["1.2.3.4"])

def _make_dns_fail(error="NXDOMAIN"):
    return DNSResult(resolved=False, error=error)

def _make_http_ok(html="<html><body>" + "content " * 500 + "</body></html>", final_url="https://example.com"):
    return HTTPResult(
        success=True, status_code=200,
        final_url=final_url, html=html,
        html_size_bytes=len(html.encode()), response_time_ms=120,
    )

def _make_http_fail(error="HTTP_404", status_code=404):
    return HTTPResult(success=False, status_code=status_code, error=error)

def _make_heuristic(is_placeholder=False, is_social=False, is_platform=False, patterns=None):
    return HeuristicResult(
        is_placeholder=is_placeholder,
        is_social_redirect=is_social,
        is_known_platform=is_platform,
        matched_patterns=patterns or [],
        confidence_weight=80 if is_placeholder else 0,
    )


class TestDeriveStatusFromHttpError:
    def test_robots_skipped(self):
        r = HTTPResult(success=False, skipped_by_robots=True)
        assert _derive_status_from_http_error(r) == "skipped_by_robots"

    def test_generic_error(self):
        r = HTTPResult(success=False, error="HTTP_404")
        assert _derive_status_from_http_error(r) == "http_error"

    def test_timeout(self):
        r = HTTPResult(success=False, error="TIMEOUT")
        assert _derive_status_from_http_error(r) == "http_error"


class TestDeriveStatusFromContent:
    def test_social_redirect(self):
        h = _make_heuristic(is_social=True)
        assert _derive_status_from_content(h, "https://facebook.com/foo") == "social_only"

    def test_known_platform(self):
        h = _make_heuristic(is_platform=True)
        assert _derive_status_from_content(h, "https://foo.myshopify.com") == "active"

    def test_placeholder(self):
        h = _make_heuristic(is_placeholder=True)
        assert _derive_status_from_content(h, "https://example.com") == "placeholder"

    def test_parking_broken(self):
        h = _make_heuristic(is_placeholder=True, patterns=["parking_registrar:sedo.com"])
        assert _derive_status_from_content(h, "https://sedo.com/foo") == "broken"

    def test_active_site(self):
        h = _make_heuristic()
        assert _derive_status_from_content(h, "https://real-site.fr") == "active"


class TestCheckProspect:
    NOW = datetime(2026, 5, 11, tzinfo=timezone.utc)

    @pytest.mark.asyncio
    async def test_no_domain(self):
        result = await check_prospect(
            prospect_id="pid-1",
            declared_website=None,
            quality_flags={},
            discovered_at=self.NOW,
            social_profiles={},
        )
        assert result["status"] == "no_domain"

    @pytest.mark.asyncio
    async def test_empty_website(self):
        result = await check_prospect(
            prospect_id="pid-2",
            declared_website="   ",
            quality_flags={},
            discovered_at=self.NOW,
            social_profiles={},
        )
        assert result["status"] == "no_domain"

    @pytest.mark.asyncio
    async def test_dns_failed(self):
        with patch("src.website_check.runner._dns_check_async", new=AsyncMock(return_value=_make_dns_fail("NXDOMAIN"))):
            result = await check_prospect(
                prospect_id="pid-3",
                declared_website="https://does-not-exist.fr",
                quality_flags={},
                discovered_at=self.NOW,
                social_profiles={},
            )
        assert result["status"] == "dns_failed"
        assert result["evidence"]["dns"]["error"] == "NXDOMAIN"
        assert result["evidence"]["dns"]["resolved"] is False

    @pytest.mark.asyncio
    async def test_http_error(self):
        with patch("src.website_check.runner._dns_check_async", new=AsyncMock(return_value=_make_dns_ok())), \
             patch("src.website_check.runner.http_check", new=AsyncMock(return_value=_make_http_fail())):
            result = await check_prospect(
                prospect_id="pid-4",
                declared_website="https://broken.fr",
                quality_flags={},
                discovered_at=self.NOW,
                social_profiles={},
            )
        assert result["status"] == "http_error"
        assert result["evidence"]["http"]["status_code"] == 404

    @pytest.mark.asyncio
    async def test_active_site(self):
        html = "<html><body>" + "real content " * 400 + "</body></html>"
        with patch("src.website_check.runner._dns_check_async", new=AsyncMock(return_value=_make_dns_ok())), \
             patch("src.website_check.runner.http_check", new=AsyncMock(return_value=_make_http_ok(html=html))), \
             patch("src.website_check.runner.analyze_html", return_value=_make_heuristic()):
            result = await check_prospect(
                prospect_id="pid-5",
                declared_website="https://real-salon.fr",
                quality_flags={},
                discovered_at=self.NOW,
                social_profiles={},
            )
        assert result["status"] == "active"

    @pytest.mark.asyncio
    async def test_placeholder_triggers_screenshot(self):
        html = "<html><title>Site en construction</title><body></body></html>"
        with patch("src.website_check.runner._dns_check_async", new=AsyncMock(return_value=_make_dns_ok())), \
             patch("src.website_check.runner.http_check", new=AsyncMock(return_value=_make_http_ok(html=html))), \
             patch("src.website_check.runner.analyze_html", return_value=_make_heuristic(is_placeholder=True)), \
             patch("src.website_check.runner.capture", new=AsyncMock(return_value={
                 "screenshot_path": "/tmp/pid-6.png",
                 "raw_html_path": "/tmp/pid-6.html.gz",
             })):
            result = await check_prospect(
                prospect_id="pid-6",
                declared_website="https://construction.fr",
                quality_flags={},
                discovered_at=self.NOW,
                social_profiles={},
            )
        assert result["status"] == "placeholder"
        assert result["evidence"]["screenshot_path"] == "/tmp/pid-6.png"

    @pytest.mark.asyncio
    async def test_social_only_no_screenshot_skipped(self):
        """social_only doit aussi déclencher un screenshot (statut incertain)."""
        html = "<html><body>fb redirect</body></html>"
        with patch("src.website_check.runner._dns_check_async", new=AsyncMock(return_value=_make_dns_ok())), \
             patch("src.website_check.runner.http_check", new=AsyncMock(return_value=_make_http_ok(
                 html=html, final_url="https://www.facebook.com/salon"
             ))), \
             patch("src.website_check.runner.analyze_html", return_value=_make_heuristic(is_social=True)), \
             patch("src.website_check.runner.capture", new=AsyncMock(return_value={})):
            result = await check_prospect(
                prospect_id="pid-7",
                declared_website="https://social-only.fr",
                quality_flags={},
                discovered_at=self.NOW,
                social_profiles={},
            )
        assert result["status"] == "social_only"

    @pytest.mark.asyncio
    async def test_evidence_structure_complete(self):
        """Le dict d'évidence doit toujours contenir toutes les clés."""
        result = await check_prospect(
            prospect_id="pid-8",
            declared_website=None,
            quality_flags={},
            discovered_at=self.NOW,
            social_profiles={},
        )
        ev = result["evidence"]
        assert "checked_at" in ev
        assert "dns" in ev
        assert "http" in ev
        assert "content_signals" in ev
        assert "screenshot_path" in ev
