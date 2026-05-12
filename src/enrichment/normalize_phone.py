"""Normalisation des numéros de téléphone vers le format E.164."""
import phonenumbers
from phonenumbers import PhoneNumberFormat, NumberParseException


def normalize_phone(raw: str | None, default_region: str = "FR") -> str | None:
    """Retourne le numéro en format E.164 (+33612345678) ou None si invalide."""
    if not raw:
        return None

    # Nettoyage basique avant parsing
    cleaned = raw.strip().replace(" ", "").replace("-", "").replace(".", "")

    try:
        number = phonenumbers.parse(cleaned, default_region)
    except NumberParseException:
        return None

    if not phonenumbers.is_valid_number(number):
        return None

    return phonenumbers.format_number(number, PhoneNumberFormat.E164)


def is_valid_phone(raw: str | None, default_region: str = "FR") -> bool:
    return normalize_phone(raw, default_region) is not None
