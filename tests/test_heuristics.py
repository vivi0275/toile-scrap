"""Tests des heuristiques de détection placeholder / parking / social."""
import pytest
from src.website_check.heuristics import analyze_html, HeuristicResult


def _load_fixture(filename: str) -> str:
    with open(f"tests/fixtures/{filename}", encoding="utf-8") as f:
        return f.read()


class TestPlaceholderDetection:
    def test_coming_soon_page(self):
        html = _load_fixture("placeholder_page.html")
        result = analyze_html(html)
        assert result.is_placeholder is True
        assert any("title_kw" in p for p in result.matched_patterns)

    def test_nginx_default_page(self):
        html = "<html><head><title>Welcome to nginx!</title></head><body><p>It works!</p></body></html>"
        result = analyze_html(html)
        assert result.is_placeholder is True

    def test_apache_default_page(self):
        html = "<html><title>Apache2 Ubuntu Default Page</title><body><p>It works!</p></body></html>"
        result = analyze_html(html)
        assert result.is_placeholder is True

    def test_domain_for_sale(self):
        html = "<html><title>Domain for Sale</title><body>Buy this domain at sedo.com</body></html>"
        result = analyze_html(html, html_size_bytes=500)
        assert result.is_placeholder is True
        assert any("parking_registrar" in p for p in result.matched_patterns)

    def test_tiny_html_flagged(self):
        html = "<html><body><p>Hello</p></body></html>"
        result = analyze_html(html, html_size_bytes=100)
        assert "html_too_small:100b" in result.matched_patterns

    def test_real_site_not_flagged(self):
        html = """
        <html>
        <head><title>Salon Julie - Coiffeur à Toulouse</title></head>
        <body>
          <h1>Bienvenue chez Salon Julie</h1>
          <nav>
            <a href="/services">Nos services</a>
            <a href="/contact">Contact</a>
            <a href="/galerie">Galerie</a>
          </nav>
          <p>Salon de coiffure au coeur de Toulouse depuis 2010.</p>
          <p>Adresse : 12 rue de la Paix, 31000 Toulouse</p>
        </body>
        </html>
        """ * 3  # assez grand
        result = analyze_html(html, html_size_bytes=5000)
        assert result.is_placeholder is False

    def test_index_of_detected(self):
        html = "<html><title>Index of /</title><body><pre>../\nfoo.html\n</pre></body></html>"
        result = analyze_html(html)
        assert result.is_placeholder is True


class TestSocialRedirect:
    def test_facebook_redirect(self):
        result = analyze_html("<html></html>", final_url="https://www.facebook.com/salonjulie")
        assert result.is_social_redirect is True
        assert result.is_placeholder is False

    def test_instagram_redirect(self):
        result = analyze_html("<html></html>", final_url="https://www.instagram.com/salonjulie/")
        assert result.is_social_redirect is True

    def test_normal_url_not_social(self):
        result = analyze_html("<html><body>contenu</body></html>", final_url="https://salonjulie.fr")
        assert result.is_social_redirect is False


class TestKnownPlatform:
    def test_shopify_site(self):
        result = analyze_html("<html></html>", final_url="https://mon-shop.myshopify.com")
        assert result.is_known_platform is True
        assert result.confidence_weight == 0

    def test_wix_site(self):
        result = analyze_html("<html></html>", final_url="https://user123.wixsite.com/mon-salon")
        assert result.is_known_platform is True

    def test_custom_domain_not_platform(self):
        result = analyze_html("<html><body>" + "x" * 3000 + "</body></html>", final_url="https://monsite.fr")
        assert result.is_known_platform is False
