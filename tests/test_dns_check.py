"""Tests du module DNS check."""
import pytest
from unittest.mock import patch, MagicMock
import dns.resolver
import dns.exception

from src.website_check.dns_check import check_dns, extract_hostname, DNSResult


class TestExtractHostname:
    def test_full_url(self):
        assert extract_hostname("https://salon-julie.fr/page") == "salon-julie.fr"

    def test_url_without_scheme(self):
        assert extract_hostname("salon-julie.fr") == "salon-julie.fr"

    def test_url_with_path(self):
        assert extract_hostname("http://www.example.com/foo/bar") == "www.example.com"

    def test_url_with_port(self):
        assert extract_hostname("https://example.com:8080") == "example.com"

    def test_empty_string(self):
        assert extract_hostname("") is None

    def test_none_input(self):
        assert extract_hostname(None) is None  # type: ignore


class TestCheckDNS:
    def _make_answer(self, addresses: list[str]):
        """Crée un faux objet dns.resolver.Answer."""
        records = [MagicMock(address=addr) for addr in addresses]
        answer = MagicMock()
        answer.__iter__ = MagicMock(return_value=iter(records))
        return answer

    def test_successful_resolution(self):
        with patch("dns.resolver.Resolver.resolve") as mock_resolve:
            mock_resolve.return_value = self._make_answer(["93.184.216.34"])
            result = check_dns("https://example.com")
        assert result.resolved is True
        assert result.error is None
        assert "93.184.216.34" in result.a_records

    def test_nxdomain(self):
        with patch("dns.resolver.Resolver.resolve") as mock_resolve:
            mock_resolve.side_effect = dns.resolver.NXDOMAIN
            result = check_dns("https://domaine-inexistant-xyz-12345.fr")
        assert result.resolved is False
        assert result.error == "NXDOMAIN"

    def test_timeout(self):
        with patch("dns.resolver.Resolver.resolve") as mock_resolve:
            mock_resolve.side_effect = dns.exception.Timeout
            result = check_dns("https://timeout-example.com")
        assert result.resolved is False
        assert result.error == "TIMEOUT"

    def test_no_nameservers(self):
        with patch("dns.resolver.Resolver.resolve") as mock_resolve:
            mock_resolve.side_effect = dns.resolver.NoNameservers
            result = check_dns("https://no-ns.example.com")
        assert result.resolved is False
        assert result.error == "NO_NAMESERVERS"

    def test_no_answer_falls_through_to_aaaa_then_fails(self):
        with patch("dns.resolver.Resolver.resolve") as mock_resolve:
            mock_resolve.side_effect = dns.resolver.NoAnswer
            result = check_dns("https://no-answer.example.com")
        assert result.resolved is False
        assert result.error == "NO_ANSWER"

    def test_invalid_url(self):
        result = check_dns("")
        assert result.resolved is False
        assert result.error == "INVALID_URL"

    def test_url_without_scheme(self):
        with patch("dns.resolver.Resolver.resolve") as mock_resolve:
            mock_resolve.return_value = self._make_answer(["1.2.3.4"])
            result = check_dns("salon-julie.fr")
        assert result.resolved is True
