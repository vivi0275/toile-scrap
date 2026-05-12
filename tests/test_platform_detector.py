"""Tests du détecteur de plateformes CMS."""
import pytest
from src.website_check.platform_detector import detect_platform, is_known_cms, PlatformResult


def _load_fixture(filename: str) -> str:
    with open(f"tests/fixtures/{filename}", encoding="utf-8") as f:
        return f.read()


class TestDetectPlatformFromHTML:
    def test_shopify_via_cdn_script(self):
        html = _load_fixture("shopify_site.html")
        result = detect_platform(html=html)
        assert result.platform == "shopify"
        assert result.confidence >= 40

    def test_wordpress_via_wp_content(self):
        html = _load_fixture("wordpress_site.html")
        result = detect_platform(html=html)
        assert result.platform == "wordpress"
        assert result.confidence >= 40

    def test_shopify_inline(self):
        html = """
        <html><head><title>Shop</title></head>
        <body>
          <script>window.Shopify = {"shop":"test.myshopify.com"};</script>
          <link href="https://cdn.shopify.com/s/files/1/style.css">
        </body></html>
        """
        result = detect_platform(html=html)
        assert result.platform == "shopify"

    def test_wix_via_static_url(self):
        html = """
        <html><body>
          <img src="https://static.wixstatic.com/media/photo.jpg">
          <script src="https://static.wixstatic.com/services/wix-thunderbolt.min.js"></script>
        </body></html>
        """
        result = detect_platform(html=html)
        assert result.platform == "wix"

    def test_squarespace_via_cdn(self):
        html = """
        <html><body>
          <script src="https://static.squarespace.com/universal/scripts-compressed/main.js"></script>
          <div class="squarespace-headers"></div>
        </body></html>
        """
        result = detect_platform(html=html)
        assert result.platform == "squarespace"

    def test_webflow_via_attribute(self):
        html = """
        <html><body data-wf-page="abc123" data-wf-site="def456">
          <img src="https://uploads-ssl.webflow.com/image.jpg">
        </body></html>
        """
        result = detect_platform(html=html)
        assert result.platform == "webflow"

    def test_plain_html_no_platform(self):
        html = """
        <html>
        <head><title>Salon Marie</title></head>
        <body>
          <h1>Bienvenue</h1>
          <p>Salon de coiffure artisanal à Toulouse.</p>
          <a href="/contact">Contact</a><a href="/services">Services</a>
        </body>
        </html>
        """ * 2
        result = detect_platform(html=html)
        assert result.platform is None

    def test_signals_list_populated(self):
        html = _load_fixture("shopify_site.html")
        result = detect_platform(html=html)
        assert len(result.signals) > 0
        assert any("shopify" in s for s in result.signals)


class TestDetectPlatformFromHeaders:
    def test_shopify_header(self):
        result = detect_platform(headers={"X-Shopify-Request-Id": "abc123"})
        assert result.platform == "shopify"
        assert result.confidence >= 60

    def test_wix_header(self):
        result = detect_platform(headers={"X-Wix-Request-Id": "xyz"})
        assert result.platform == "wix"

    def test_squarespace_server_header(self):
        result = detect_platform(headers={"Server": "Squarespace"})
        assert result.platform == "squarespace"

    def test_no_headers(self):
        result = detect_platform(headers={})
        assert result.platform is None

    def test_headers_combined_with_html(self):
        html = _load_fixture("shopify_site.html")
        result = detect_platform(
            html=html,
            headers={"X-Shopify-Stage": "production"},
        )
        assert result.platform == "shopify"
        assert result.confidence >= 80  # HTML + header = plus confiant


class TestIsKnownCMS:
    def test_shopify_detected(self):
        html = _load_fixture("shopify_site.html")
        assert is_known_cms(html=html) is True

    def test_wordpress_detected(self):
        html = _load_fixture("wordpress_site.html")
        assert is_known_cms(html=html) is True

    def test_plain_site_not_cms(self):
        html = "<html><body>" + "du contenu " * 300 + "</body></html>"
        assert is_known_cms(html=html) is False

    def test_high_confidence_threshold(self):
        html = _load_fixture("shopify_site.html")
        # Avec un seuil très haut, seules les signatures multiples passent
        result = detect_platform(html=html)
        assert is_known_cms(html=html, min_confidence=result.confidence) is True

    def test_header_only_sufficient(self):
        assert is_known_cms(headers={"X-Shopify-Request-Id": "abc"}) is True
