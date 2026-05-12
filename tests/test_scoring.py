"""Tests du scoring No-Website Confidence."""
import pytest
from datetime import datetime, timezone, timedelta
from src.scoring import compute_score


class TestScoring:
    def test_no_domain_base(self):
        score = compute_score("no_domain")
        assert score == 80

    def test_dns_failed_base(self):
        score = compute_score("dns_failed")
        assert score == 90

    def test_active_returns_zero(self):
        score = compute_score("active")
        assert score == 0

    def test_unknown_status_returns_zero(self):
        score = compute_score("unknown_xyz")
        assert score == 0

    def test_screenshot_bonus(self):
        base = compute_score("placeholder")
        with_screenshot = compute_score("placeholder", has_screenshot=True)
        assert with_screenshot == base + 5

    def test_multi_source_bonus(self):
        base = compute_score("dns_failed")
        multi = compute_score("dns_failed", verified_on_multiple_sources=True)
        assert multi == base + 3

    def test_full_contact_bonus(self):
        base = compute_score("http_error")
        full = compute_score("http_error", has_phone=True, has_address=True, has_category=True)
        assert full == base + 5

    def test_phone_only_bonus(self):
        base = compute_score("http_error")
        with_phone = compute_score("http_error", has_phone=True)
        assert with_phone == base + 3

    def test_age_penalty(self):
        old_date = datetime.now(timezone.utc) - timedelta(days=6 * 30)  # 6 mois
        score_old = compute_score("no_domain", discovered_at=old_date)
        score_new = compute_score("no_domain", discovered_at=datetime.now(timezone.utc))
        assert score_old < score_new
        assert score_new - score_old == 6  # 1 par mois

    def test_age_penalty_capped_at_10(self):
        very_old = datetime.now(timezone.utc) - timedelta(days=24 * 30)  # 24 mois
        score = compute_score("no_domain", discovered_at=very_old)
        assert score == 80 - 10  # cap à -10

    def test_social_penalty(self):
        base = compute_score("social_only")
        with_social = compute_score(
            "social_only",
            social_profiles={"facebook": "https://fb.com/test"},
        )
        assert with_social == base - 10

    def test_gmb_penalty(self):
        base = compute_score("placeholder")
        with_gmb = compute_score("placeholder", has_gmb_recent_posts=True)
        assert with_gmb == base - 15

    def test_score_clamped_to_100(self):
        score = compute_score(
            "dns_failed",
            has_screenshot=True,
            verified_on_multiple_sources=True,
            has_phone=True,
            has_address=True,
            has_category=True,
        )
        assert score <= 100

    def test_score_clamped_to_0(self):
        very_old = datetime.now(timezone.utc) - timedelta(days=100 * 30)
        score = compute_score(
            "social_only",
            discovered_at=very_old,
            social_profiles={"facebook": "x"},
            has_gmb_recent_posts=True,
        )
        assert score >= 0
