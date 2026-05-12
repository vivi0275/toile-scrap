"""Tests du dédoublonnage."""
import pytest
from src.dedup.hash import compute_dedup_hash


class TestDedupHash:
    def test_same_inputs_same_hash(self):
        h1 = compute_dedup_hash("Salon Julie", "0612345678", "31000")
        h2 = compute_dedup_hash("Salon Julie", "0612345678", "31000")
        assert h1 == h2

    def test_case_insensitive_name(self):
        h1 = compute_dedup_hash("SALON JULIE", "0612345678", "31000")
        h2 = compute_dedup_hash("salon julie", "0612345678", "31000")
        assert h1 == h2

    def test_accent_insensitive_name(self):
        h1 = compute_dedup_hash("Boulangerie André", "0561000000", "31000")
        h2 = compute_dedup_hash("Boulangerie Andre", "0561000000", "31000")
        assert h1 == h2

    def test_phone_normalization_idempotent(self):
        # Même numéro, formats différents → même hash
        h1 = compute_dedup_hash("Coiffeur Martin", "06 12 34 56 78", "75001")
        h2 = compute_dedup_hash("Coiffeur Martin", "+33612345678", "75001")
        assert h1 == h2

    def test_different_phone_different_hash(self):
        h1 = compute_dedup_hash("Coiffeur Martin", "0612345678", "75001")
        h2 = compute_dedup_hash("Coiffeur Martin", "0698765432", "75001")
        assert h1 != h2

    def test_different_postal_code_different_hash(self):
        h1 = compute_dedup_hash("Le Petit Bistrot", "", "31000")
        h2 = compute_dedup_hash("Le Petit Bistrot", "", "31200")
        assert h1 != h2

    def test_returns_hex_string(self):
        h = compute_dedup_hash("Test", "0600000000", "00000")
        assert len(h) == 64
        assert all(c in "0123456789abcdef" for c in h)

    def test_empty_name_doesnt_crash(self):
        h = compute_dedup_hash("", "", "")
        assert isinstance(h, str)
        assert len(h) == 64
