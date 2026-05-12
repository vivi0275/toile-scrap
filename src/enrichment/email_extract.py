"""Extraction et validation d'emails — uniquement les emails génériques (RGPD).

RGPD : N'extraire que les emails génériques (contact@, info@, etc.).
Ne jamais collecter ni stocker des emails nominatifs sans consentement explicite.
"""
import re

# RFC 5322 simplifié
_EMAIL_RE = re.compile(
    r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b"
)

# Préfixes considérés comme génériques (B2B, pas d'identification de personne physique)
GENERIC_PREFIXES = frozenset({
    "contact", "info", "information", "accueil", "bonjour",
    "commande", "commandes", "reservation", "reservations",
    "devis", "hello", "pro", "pro-contact", "mairie", "service",
    "services", "admin", "administration", "rdv", "prise-de-contact",
    "bienvenue", "welcome", "secretariat", "secretariat-general",
    "courrier", "message", "general", "support",
})


def is_generic_email(email: str) -> bool:
    """Retourne True uniquement si l'email est générique (non nominatif)."""
    local = email.lower().split("@")[0]
    # Supprime les chiffres de fin (contact2@, info1@)
    local_clean = local.rstrip("0123456789").rstrip(".-_")
    return local_clean in GENERIC_PREFIXES


def extract_emails_from_text(text: str) -> list[str]:
    """Extrait les emails génériques d'un texte HTML ou brut."""
    found = _EMAIL_RE.findall(text)
    return [e.lower() for e in found if is_generic_email(e)]


def validate_email_syntax(email: str) -> bool:
    return bool(_EMAIL_RE.fullmatch(email.strip()))
