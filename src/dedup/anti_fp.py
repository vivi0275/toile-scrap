"""Anti-faux positifs — filtres appliqués avant insertion d'un prospect.

Toutes les fonctions sont pures (sans I/O) pour être entièrement testables.
Le runner de discovery appelle `evaluate_exclusion()` avant tout INSERT.
"""
from src.website_check.heuristics import KNOWN_WEBSITE_PLATFORMS, SOCIAL_DOMAINS

# Catégories hors scope — pas de site web à vendre pour ces types
OUT_OF_SCOPE_CATEGORIES: frozenset[str] = frozenset({
    # Administrations
    "government", "public_building", "townhall", "courthouse", "police", "fire_station",
    "post_office", "embassy", "consulate",
    # Associations / culte
    "place_of_worship", "church", "mosque", "synagogue", "temple", "religion",
    "community_centre", "social_facility",
    # Finance / assurance (sites déjà très présents)
    "bank", "bureau_de_change", "atm", "insurance",
    # Grande distribution (chaînes nationales)
    "supermarket", "hypermarket", "department_store",
    # Santé institutionnelle
    "hospital", "clinic", "doctors",
    # Éducation publique
    "school", "university", "college", "kindergarten",
    # Logistique
    "fuel", "parking",
})

# Plateformes de site connues (copie de heuristics pour éviter l'import circulaire ailleurs)
_PLATFORM_HOSTS: tuple[str, ...] = tuple(KNOWN_WEBSITE_PLATFORMS)
_SOCIAL_HOSTS: tuple[str, ...] = tuple(SOCIAL_DOMAINS)


def check_category_scope(category: str | None) -> tuple[bool, str | None]:
    """
    Retourne (True, None) si la catégorie est dans scope,
    (False, reason) sinon.
    """
    if not category:
        return True, None  # catégorie inconnue → on garde, pas d'exclusion automatique
    if category.lower() in OUT_OF_SCOPE_CATEGORIES:
        return False, "out_of_scope_category"
    return True, None


def check_contact_quality(
    phone: str | None,
    address_raw: str | None,
    address_normalized: dict | None = None,
) -> tuple[bool, str | None]:
    """
    Retourne (True, None) si les coordonnées de contact sont suffisantes.
    Un prospect sans téléphone ET sans adresse n'est pas démarchable.
    """
    has_phone = bool(phone and phone.strip())
    has_address = bool(
        (address_raw and len(address_raw.strip()) > 5)
        or (address_normalized and address_normalized.get("postal_code"))
    )
    if not has_phone and not has_address:
        return False, "insufficient_contact"
    return True, None


def check_platform_subdomain(url: str | None) -> tuple[bool, str | None]:
    """
    Retourne (True, platform_name) si l'URL est un sous-domaine d'une plateforme connue.
    Ces prospects ont déjà un site → ne pas les inclure.

    Note : la détection de CMS sur domaine custom se fait dans platform_detector.py.
    Cette fonction couvre uniquement les sous-domaines évidents (*.myshopify.com, etc.).
    """
    if not url:
        return False, None
    url_lower = url.lower()
    for host in _PLATFORM_HOSTS:
        if host in url_lower:
            return True, f"platform_subdomain:{host}"
    return False, None


def evaluate_exclusion(
    category: str | None = None,
    phone: str | None = None,
    address_raw: str | None = None,
    address_normalized: dict | None = None,
    declared_website: str | None = None,
) -> tuple[bool, str | None]:
    """
    Évalue si un prospect doit être exclu avant insertion.
    Retourne (is_excluded: bool, exclusion_reason: str | None).

    Ordre d'évaluation :
    1. Catégorie hors scope
    2. Contact insuffisant
    3. Sous-domaine plateforme connue
    """
    in_scope, reason = check_category_scope(category)
    if not in_scope:
        return True, reason

    ok_contact, reason = check_contact_quality(phone, address_raw, address_normalized)
    if not ok_contact:
        return True, reason

    on_platform, reason = check_platform_subdomain(declared_website)
    if on_platform:
        return True, reason

    return False, None
