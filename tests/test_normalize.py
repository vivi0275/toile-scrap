"""Tests de normalisation téléphone et email."""
import pytest
from src.enrichment.normalize_phone import normalize_phone, is_valid_phone
from src.enrichment.email_extract import (
    is_generic_email,
    extract_emails_from_text,
    validate_email_syntax,
)


class TestNormalizePhone:
    def test_french_local_format(self):
        assert normalize_phone("06 12 34 56 78") == "+33612345678"

    def test_french_dots(self):
        assert normalize_phone("06.12.34.56.78") == "+33612345678"

    def test_french_dashes(self):
        assert normalize_phone("06-12-34-56-78") == "+33612345678"

    def test_international_format(self):
        assert normalize_phone("+33612345678") == "+33612345678"

    def test_landline(self):
        assert normalize_phone("05 61 00 00 00") == "+33561000000"

    def test_invalid_number(self):
        assert normalize_phone("123") is None

    def test_none_input(self):
        assert normalize_phone(None) is None

    def test_empty_string(self):
        assert normalize_phone("") is None

    def test_is_valid_phone(self):
        assert is_valid_phone("0612345678") is True
        assert is_valid_phone("abc") is False
        assert is_valid_phone(None) is False


class TestEmailExtract:
    def test_generic_contact(self):
        assert is_generic_email("contact@salon.fr") is True

    def test_generic_info(self):
        assert is_generic_email("info@boulangerie.com") is True

    def test_generic_accueil(self):
        assert is_generic_email("accueil@restaurant.fr") is True

    def test_nominative_rejected(self):
        assert is_generic_email("jean.dupont@salon.fr") is False

    def test_nominative_prenom(self):
        assert is_generic_email("marie@salon.fr") is False

    def test_extract_from_html(self):
        html = '<a href="mailto:contact@monsite.fr">Nous écrire</a> ou info@monsite.fr'
        emails = extract_emails_from_text(html)
        assert "contact@monsite.fr" in emails
        assert "info@monsite.fr" in emails

    def test_extract_rejects_nominative(self):
        html = "Contactez Jean Dupont : jean.dupont@salon.fr"
        emails = extract_emails_from_text(html)
        assert emails == []

    def test_validate_syntax_valid(self):
        assert validate_email_syntax("contact@test.com") is True

    def test_validate_syntax_invalid(self):
        assert validate_email_syntax("pas-un-email") is False
