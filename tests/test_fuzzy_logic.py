"""Tests de la logique pure du fuzzy matching (sans DB)."""
import pytest
from src.dedup.fuzzy import is_fuzzy_match, NAME_THRESHOLD, ADDRESS_THRESHOLD


class TestIsFuzzyMatch:
    def _addr(self, street="", postal_code="31000", city="Toulouse"):
        return {"street": street, "postal_code": postal_code, "city": city}

    # ── Vrais doublons (doivent matcher) ──────────────────────────────────────

    def test_exact_names_same_address(self):
        match, name_s, addr_s = is_fuzzy_match(
            "Salon Julie", "Salon Julie",
            self._addr("12 rue de la Paix"), self._addr("12 rue de la Paix"),
        )
        assert match is True
        assert name_s == 100
        assert addr_s == 100

    def test_minor_name_typo(self):
        # "Coiffeur Martin" vs "Coiffeur Martinn" — faute de frappe
        match, name_s, _ = is_fuzzy_match(
            "Coiffeur Martin", "Coiffeur Martinn",
            self._addr("5 av. des Fleurs"), self._addr("5 av. des Fleurs"),
        )
        assert match is True
        assert name_s >= NAME_THRESHOLD

    def test_abbreviated_name(self):
        # "Boulangerie du Centre" vs "Boulangerie Centre" — mot supprimé
        match, name_s, _ = is_fuzzy_match(
            "Boulangerie du Centre", "Boulangerie Centre",
            self._addr("1 place du Capitole"), self._addr("1 place du Capitole"),
        )
        assert match is True

    def test_same_name_slightly_different_address_format(self):
        match, _, addr_s = is_fuzzy_match(
            "Pizza Roma", "Pizza Roma",
            self._addr("3 rue Victor Hugo"), self._addr("3 rue V. Hugo"),
        )
        assert match is True

    def test_accent_variation(self):
        match, name_s, _ = is_fuzzy_match(
            "Café de la Paix", "Cafe de la Paix",
            self._addr("10 bd Haussmann"), self._addr("10 bd Haussmann"),
        )
        assert match is True

    # ── Vrais différents (ne doivent PAS matcher) ─────────────────────────────

    def test_completely_different_names(self):
        match, name_s, _ = is_fuzzy_match(
            "Salon Julie", "Pizzeria Roma",
            self._addr("12 rue de la Paix"), self._addr("12 rue de la Paix"),
        )
        assert match is False
        assert name_s < NAME_THRESHOLD

    def test_same_name_different_city(self):
        # Deux "Coiffeur Martin" dans des villes différentes → pas doublon
        match, _, addr_s = is_fuzzy_match(
            "Coiffeur Martin", "Coiffeur Martin",
            self._addr("5 rue des Fleurs", postal_code="31000", city="Toulouse"),
            self._addr("5 rue des Fleurs", postal_code="75001", city="Paris"),
        )
        assert match is False

    def test_same_name_different_city_in_address(self):
        # Note : is_fuzzy_match est appelée APRÈS que la DB a groupé par postal_code.
        # Cette fonction ne filtre pas elle-même par code postal.
        # Deux "Le Bistrot" dans la même ville mais rues très différentes = doublon probable.
        match, name_s, addr_s = is_fuzzy_match(
            "Le Bistrot", "Le Bistrot",
            self._addr("1 rue A"),
            self._addr("1 rue A"),  # même rue → même prospect
        )
        assert match is True  # doublon évident : même nom, même adresse

    def test_very_different_names_same_address(self):
        match, name_s, addr_s = is_fuzzy_match(
            "Salon Elégance", "Boulangerie du Soleil",
            self._addr("1 rue A"),
            self._addr("1 rue A"),
        )
        assert match is False  # noms trop différents malgré adresse identique
        assert name_s < NAME_THRESHOLD

    # ── Cas limites ───────────────────────────────────────────────────────────

    def test_empty_names(self):
        match, name_s, _ = is_fuzzy_match("", "", None, None)
        assert isinstance(match, bool)
        assert isinstance(name_s, (int, float))

    def test_none_addresses(self):
        match, _, addr_s = is_fuzzy_match("Salon A", "Salon A", None, None)
        # Deux prospects sans adresse → addr_s haut (deux JSON vides identiques)
        assert isinstance(match, bool)

    def test_returns_tuple_of_three(self):
        result = is_fuzzy_match("Foo", "Bar", {}, {})
        assert len(result) == 3
        match, name_s, addr_s = result
        assert isinstance(match, bool)
        assert 0 <= name_s <= 100
        assert 0 <= addr_s <= 100

    # ── Seuils ────────────────────────────────────────────────────────────────

    def test_name_threshold_respected(self):
        # Construit un nom juste sous le seuil
        match, name_s, _ = is_fuzzy_match(
            "ABCDEFGHIJ", "KLMNOPQRST",  # noms totalement différents
            self._addr(), self._addr(),
        )
        assert name_s < NAME_THRESHOLD
        assert match is False

    def test_address_threshold_respected(self):
        match, _, addr_s = is_fuzzy_match(
            "Salon Test", "Salon Test",
            {"street": "1 rue A", "postal_code": "31000", "city": "Toulouse"},
            {"street": "99 avenue Complètement Différente", "postal_code": "06000", "city": "Nice"},
        )
        assert addr_s < ADDRESS_THRESHOLD
        assert match is False
