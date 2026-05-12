"""Calcul du score "No-Website Confidence" (0..100)."""
from datetime import datetime, timezone

# Scores de base par statut
BASE_STATUS_SCORES: dict[str, int] = {
    "no_domain":    80,
    "dns_failed":   90,
    "http_error":   70,
    "placeholder":  75,
    "broken":       75,
    "social_only":  60,
}

# Plateformes considérées comme "présence active en ligne" → score abaissé
ACTIVE_SOCIAL_PLATFORMS = frozenset({"facebook", "instagram", "tiktok", "youtube"})


def compute_score(
    website_status: str,
    has_screenshot: bool = False,
    verified_on_multiple_sources: bool = False,
    has_phone: bool = False,
    has_address: bool = False,
    has_category: bool = False,
    discovered_at: datetime | None = None,
    social_profiles: dict | None = None,
    has_gmb_recent_posts: bool = False,
) -> int:
    base = BASE_STATUS_SCORES.get(website_status, 0)
    if base == 0:
        return 0  # statut "active" ou inconnu → exclu du flux

    score = base

    # Bonus preuve
    if has_screenshot:
        score += 5
    if verified_on_multiple_sources:
        score += 3

    # Bonus qualité contact
    if has_phone and has_address and has_category:
        score += 5
    elif has_phone:
        score += 3

    # Pénalité ancienneté
    if discovered_at:
        now = datetime.now(timezone.utc)
        months_old = max(0, (now - discovered_at).days // 30)
        score -= min(months_old, 10)  # cap à -10

    # Pénalité présence sociale active récente
    if social_profiles:
        active = any(
            k in ACTIVE_SOCIAL_PLATFORMS
            for k in social_profiles.keys()
        )
        if active:
            score -= 10

    # Pénalité Google My Business avec posts récents
    if has_gmb_recent_posts:
        score -= 15

    return max(0, min(100, score))
