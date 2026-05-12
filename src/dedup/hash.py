"""Calcul du hash de dédoublonnage strict."""
import hashlib
from slugify import slugify
from src.enrichment.normalize_phone import normalize_phone


def compute_dedup_hash(
    business_name: str,
    phone: str = "",
    postal_code: str = "",
) -> str:
    """
    Hash SHA-256 déterministe basé sur nom slugifié + téléphone E.164 + code postal.
    Deux prospects identiques depuis des sources différentes partageront le même hash.
    """
    phone_normalized = normalize_phone(phone) or phone or ""
    parts = [
        slugify(business_name or ""),
        phone_normalized.strip(),
        (postal_code or "").strip(),
    ]
    raw = "|".join(parts).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()
