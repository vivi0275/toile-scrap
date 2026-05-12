"""Heuristiques de détection de sites placeholder / parking / broken.

Chaque règle est annotée avec un poids et une raison.
La détection est cumulative : plusieurs signaux faibles = détection forte.
"""
from dataclasses import dataclass
import re

# Mots-clés dans <title> ou <h1> indiquant un placeholder
PLACEHOLDER_TITLE_KEYWORDS = [
    "default page",
    "coming soon",
    "site en construction",
    "en construction",
    "bientôt disponible",
    "bientot disponible",
    "domain for sale",
    "this domain is parked",
    "domain parked",
    "parked domain",
    "parked free",
    "welcome to nginx",
    "apache2 default page",
    "apache2 ubuntu default page",
    "it works!",
    "it works",
    "index of /",
    "403 forbidden",
    "404 not found",
    "page not found",
    "under construction",
    "maintenance",
    "site web en cours",
    "site en cours de création",
    "prochainement",
]

# Registrars / services de parking connus
PARKING_REGISTRARS = [
    "sedo.com",
    "sedoparking.com",
    "godaddy.com/parking",
    "dan.com",
    "afternic.com",
    "hugedomains.com",
    "bodis.com",
    "parkingcrew.com",
    "domainsponsor.com",
    "above.com",
    "namedrive.com",
]

# Plateformes qui hébergent de vrais sites (ne pas signaler comme "sans site")
KNOWN_WEBSITE_PLATFORMS = [
    "myshopify.com",
    "shopify.com",
    "wixsite.com",
    "wix.com",
    "squarespace.com",
    "webflow.io",
    "webflow.com",
    "wordpress.com",
    "jimdo.com",
    "strikingly.com",
    "weebly.com",
    "site123.me",
    "launchrock.com",
    "carrd.co",
]

# Plateformes sociales — présence ≠ site web
SOCIAL_DOMAINS = [
    "facebook.com",
    "fb.com",
    "instagram.com",
    "tiktok.com",
    "linkedin.com",
    "twitter.com",
    "x.com",
    "youtube.com",
]

# Taille HTML en-dessous de laquelle on soupçonne un placeholder
PLACEHOLDER_MIN_HTML_BYTES = 2000


@dataclass
class HeuristicResult:
    is_placeholder: bool
    is_social_redirect: bool
    is_known_platform: bool
    matched_patterns: list[str]
    confidence_weight: int  # 0-100, cumul des poids des règles déclenchées


def analyze_html(
    html: str,
    final_url: str = "",
    html_size_bytes: int | None = None,
) -> HeuristicResult:
    matched: list[str] = []
    weight = 0

    html_lower = html.lower()
    size = html_size_bytes or len(html.encode("utf-8"))

    # ── Redirection vers réseau social ───────────────────────────────────────
    is_social = any(domain in final_url.lower() for domain in SOCIAL_DOMAINS)
    if is_social:
        matched.append("social_redirect")
        return HeuristicResult(
            is_placeholder=False,
            is_social_redirect=True,
            is_known_platform=False,
            matched_patterns=matched,
            confidence_weight=65,
        )

    # ── Plateforme de site connue → pas un "sans site" ───────────────────────
    is_platform = any(p in final_url.lower() for p in KNOWN_WEBSITE_PLATFORMS)
    if is_platform:
        for p in KNOWN_WEBSITE_PLATFORMS:
            if p in final_url.lower():
                matched.append(f"known_platform:{p}")
        return HeuristicResult(
            is_placeholder=False,
            is_social_redirect=False,
            is_known_platform=True,
            matched_patterns=matched,
            confidence_weight=0,
        )

    # ── Mots-clés placeholder dans title / h1 ────────────────────────────────
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html_lower, re.DOTALL)
    h1_match = re.search(r"<h1[^>]*>(.*?)</h1>", html_lower, re.DOTALL)
    title_text = (title_match.group(1) if title_match else "").strip()
    h1_text = (h1_match.group(1) if h1_match else "").strip()
    searchable = f"{title_text} {h1_text}"

    for kw in PLACEHOLDER_TITLE_KEYWORDS:
        if kw in searchable:
            matched.append(f"title_kw:{kw}")
            weight += 30
            break  # un seul match de titre suffit

    # ── Service de parking ───────────────────────────────────────────────────
    for registrar in PARKING_REGISTRARS:
        if registrar in html_lower or registrar in final_url.lower():
            matched.append(f"parking_registrar:{registrar}")
            weight += 35
            break

    # ── Page trop petite ─────────────────────────────────────────────────────
    if size < PLACEHOLDER_MIN_HTML_BYTES:
        matched.append(f"html_too_small:{size}b")
        weight += 20

    # ── Aucun lien interne ───────────────────────────────────────────────────
    internal_links = re.findall(r'href=["\'](?!https?://|mailto:|tel:|#|javascript)([^"\']+)["\']', html_lower)
    if not internal_links:
        matched.append("no_internal_links")
        weight += 15

    is_placeholder = weight >= 30  # seuil : au moins un signal fort ou deux faibles

    return HeuristicResult(
        is_placeholder=is_placeholder,
        is_social_redirect=False,
        is_known_platform=False,
        matched_patterns=matched,
        confidence_weight=min(100, weight),
    )


def is_on_known_platform(url: str) -> bool:
    return any(p in url.lower() for p in KNOWN_WEBSITE_PLATFORMS)


def is_social_redirect(url: str) -> bool:
    return any(d in url.lower() for d in SOCIAL_DOMAINS)
