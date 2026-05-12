"""Tests des anti-faux positifs."""
import pytest
from src.dedup.anti_fp import (
    check_category_scope,
    check_contact_quality,
    check_platform_subdomain,
    evaluate_exclusion,
    OUT_OF_SCOPE_CATEGORIES,
)


class TestCheckCategoryScope:
    def test_hairdresser_in_scope(self):
        ok, reason = check_category_scope("hairdresser")
        assert ok is True
        assert reason is None

    def test_restaurant_in_scope(self):
        ok, _ = check_category_scope("restaurant")
        assert ok is True

    def test_bank_out_of_scope(self):
        ok, reason = check_category_scope("bank")
        assert ok is False
        assert reason == "out_of_scope_category"

    def test_government_out_of_scope(self):
        ok, reason = check_category_scope("government")
        assert ok is False

    def test_hospital_out_of_scope(self):
        ok, reason = check_category_scope("hospital")
        assert ok is False

    def test_none_category_accepted(self):
        # Catégorie inconnue → on garde (pas d'exclusion automatique)
        ok, reason = check_category_scope(None)
        assert ok is True

    def test_unknown_category_accepted(self):
        ok, _ = check_category_scope("some_unknown_category")
        assert ok is True

    def test_all_out_of_scope_categories_excluded(self):
        for cat in OUT_OF_SCOPE_CATEGORIES:
            ok, reason = check_category_scope(cat)
            assert ok is False, f"{cat} devrait être hors scope"
            assert reason == "out_of_scope_category"


class TestCheckContactQuality:
    def test_phone_and_address(self):
        ok, reason = check_contact_quality("0612345678", "12 rue de la Paix 31000 Toulouse")
        assert ok is True

    def test_phone_only(self):
        ok, _ = check_contact_quality("0612345678", None)
        assert ok is True

    def test_address_only(self):
        ok, _ = check_contact_quality(None, "12 rue de la Paix 31000 Toulouse")
        assert ok is True

    def test_postal_code_in_normalized(self):
        ok, _ = check_contact_quality(None, None, address_normalized={"postal_code": "31000"})
        assert ok is True

    def test_neither_phone_nor_address(self):
        ok, reason = check_contact_quality(None, None)
        assert ok is False
        assert reason == "insufficient_contact"

    def test_empty_strings_count_as_missing(self):
        ok, reason = check_contact_quality("  ", "   ")
        assert ok is False
        assert reason == "insufficient_contact"

    def test_short_address_counts_as_missing(self):
        ok, reason = check_contact_quality(None, "A")
        assert ok is False

    def test_address_long_enough(self):
        ok, _ = check_contact_quality(None, "12 rue de la Paix")
        assert ok is True


class TestCheckPlatformSubdomain:
    def test_shopify_subdomain(self):
        on_platform, reason = check_platform_subdomain("https://mon-shop.myshopify.com")
        assert on_platform is True
        assert "shopify" in reason

    def test_wix_subdomain(self):
        on_platform, reason = check_platform_subdomain("https://user.wixsite.com/mon-salon")
        assert on_platform is True

    def test_squarespace_subdomain(self):
        on_platform, _ = check_platform_subdomain("https://monsalon.squarespace.com")
        assert on_platform is True

    def test_custom_domain_not_platform(self):
        on_platform, _ = check_platform_subdomain("https://monsalon.fr")
        assert on_platform is False

    def test_none_url(self):
        on_platform, _ = check_platform_subdomain(None)
        assert on_platform is False

    def test_wordpress_com_subdomain(self):
        on_platform, _ = check_platform_subdomain("https://monsalon.wordpress.com")
        assert on_platform is True


class TestEvaluateExclusion:
    def test_good_prospect_not_excluded(self):
        excluded, reason = evaluate_exclusion(
            category="hairdresser",
            phone="0612345678",
            address_raw="12 rue de la Paix 31000 Toulouse",
        )
        assert excluded is False
        assert reason is None

    def test_bank_excluded(self):
        excluded, reason = evaluate_exclusion(
            category="bank",
            phone="0561000000",
            address_raw="1 place Capitole 31000 Toulouse",
        )
        assert excluded is True
        assert reason == "out_of_scope_category"

    def test_no_contact_excluded(self):
        excluded, reason = evaluate_exclusion(
            category="hairdresser",
            phone=None,
            address_raw=None,
        )
        assert excluded is True
        assert reason == "insufficient_contact"

    def test_shopify_subdomain_excluded(self):
        excluded, reason = evaluate_exclusion(
            category="clothes",
            phone="0612345678",
            address_raw="5 rue du Commerce 75001 Paris",
            declared_website="https://ma-boutique.myshopify.com",
        )
        assert excluded is True
        assert "platform_subdomain" in reason

    def test_category_checked_before_contact(self):
        # La catégorie hors scope prime sur le manque de contact
        excluded, reason = evaluate_exclusion(
            category="hospital",
            phone=None,
            address_raw=None,
        )
        assert reason == "out_of_scope_category"

    def test_none_website_not_excluded(self):
        excluded, _ = evaluate_exclusion(
            category="bakery",
            phone="0561000000",
            address_raw="3 rue du Four 31000 Toulouse",
            declared_website=None,
        )
        assert excluded is False
