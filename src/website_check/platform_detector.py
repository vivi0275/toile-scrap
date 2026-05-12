"""Détection de plateforme CMS sur domaine custom.

Complète heuristics.py (qui détecte les sous-domaines) en identifiant
les sites Shopify/Wix/WordPress même quand ils utilisent leur propre domaine.
Utilisé dans le runner pour reclasser "active" en "active_platform".

Retourne (platform: str | None, confidence: int 0-100).
"""
from dataclasses import dataclass
import re


@dataclass
class PlatformResult:
    platform: str | None     # "shopify" | "wix" | "wordpress" | ... | None
    confidence: int          # 0-100
    signals: list[str]       # traces des règles déclenchées


# ── Signatures par plateforme ─────────────────────────────────────────────────

# En-têtes HTTP (clé lowercase → pattern dans la valeur)
HEADER_SIGNATURES: dict[str, list[tuple[str, str]]] = {
    "shopify": [
        ("x-shopify-stage", ""),             # présence suffit
        ("x-shopify-request-id", ""),
        ("server", "shopify"),
        ("x-powered-by", "shopify"),
    ],
    "wix": [
        ("x-wix-request-id", ""),
        ("x-seen-by", "wix"),
        ("server", "wix"),
    ],
    "wordpress": [
        ("x-powered-by", "php"),             # faible — nécessite confirmation HTML
        ("link", "wp-json"),
    ],
    "squarespace": [
        ("server", "squarespace"),
        ("x-served-by", "squarespace"),
    ],
    "webflow": [
        ("x-wf-", ""),                       # x-wf-request-id etc.
        ("server", "webflow"),
    ],
    "jimdo": [
        ("server", "jimdo"),
        ("x-jimdo", ""),
    ],
    "prestashop": [
        ("x-powered-by", "prestashop"),
    ],
}

# Patterns dans le HTML (regex sur le contenu complet)
HTML_SIGNATURES: dict[str, list[str]] = {
    "shopify": [
        r'cdn\.shopify\.com',
        r'shopify\.com/s/files',
        r'"myshopify\.com"',
        r'Shopify\.theme',
        r'window\.Shopify\s*=',
    ],
    "wix": [
        r'static\.wixstatic\.com',
        r'wixsite\.com',
        r'X-Wix-Published-Version',
        r'"wix-code-sdk"',
        r'window\.__WIX_WARMUP_DATA__',
    ],
    "wordpress": [
        r'/wp-content/',
        r'/wp-includes/',
        r'<meta name=["\']generator["\'] content=["\']WordPress',
        r'wp-json',
    ],
    "squarespace": [
        r'static\.squarespace\.com',
        r'squarespace\.com/universal/',
        r'"squarespace-headers"',
        r'<meta generator.*squarespace',
    ],
    "webflow": [
        r'assets\.website-files\.com',
        r'uploads-ssl\.webflow\.com',
        r'"webflow-badge"',
        r'data-wf-page',
    ],
    "jimdo": [
        r'jimdo\.com/[^"]+\.js',
        r'jimdostatic\.com',
    ],
    "prestashop": [
        r'/themes/[^/]+/assets/',
        r'<meta name=["\']generator["\'] content=["\']PrestaShop',
        r'prestashop',
    ],
    "woocommerce": [
        r'wp-content/plugins/woocommerce',
        r'"woocommerce"',
        r'wc-cart',
    ],
    "magento": [
        r'Mage\.Cookies',
        r'/mage/cookies\.js',
        r'<meta name=["\']generator["\'] content=["\']Magento',
    ],
}

# Poids de confiance par type de signal
HEADER_WEIGHT = 60    # les en-têtes sont très fiables
HTML_WEIGHT = 40      # le HTML peut être mutualisé / faux positif


def detect_platform(
    html: str = "",
    headers: dict | None = None,
    final_url: str = "",
) -> PlatformResult:
    """
    Analyse le HTML et les en-têtes HTTP pour identifier la plateforme.
    Retourne None si aucune plateforme détectée.
    """
    html_lower = html.lower()
    headers_lower = {k.lower(): v.lower() for k, v in (headers or {}).items()}
    url_lower = (final_url or "").lower()
    signals: list[str] = []
    scores: dict[str, int] = {}

    # ── 1. En-têtes HTTP ─────────────────────────────────────────────────────
    for platform, sigs in HEADER_SIGNATURES.items():
        for header_key, header_val in sigs:
            # Cherche la clé (ou un préfixe si elle finit par "-")
            key_prefix = header_key.rstrip("-")
            matched_headers = [
                k for k in headers_lower
                if k == key_prefix or (header_key.endswith("-") and k.startswith(key_prefix))
            ]
            for matched_key in matched_headers:
                if not header_val or header_val in headers_lower.get(matched_key, ""):
                    signals.append(f"header:{matched_key}:{platform}")
                    scores[platform] = scores.get(platform, 0) + HEADER_WEIGHT

    # ── 2. Patterns HTML ─────────────────────────────────────────────────────
    for platform, patterns in HTML_SIGNATURES.items():
        matched_count = 0
        for pattern in patterns:
            if re.search(pattern, html_lower, re.IGNORECASE):
                signals.append(f"html:{pattern[:30]}:{platform}")
                matched_count += 1
        if matched_count:
            # Plusieurs patterns du même CMS = plus de confiance
            scores[platform] = scores.get(platform, 0) + HTML_WEIGHT * min(matched_count, 2)

    if not scores:
        return PlatformResult(platform=None, confidence=0, signals=[])

    best = max(scores, key=lambda p: scores[p])
    confidence = min(100, scores[best])

    return PlatformResult(platform=best, confidence=confidence, signals=signals)


def is_known_cms(
    html: str = "",
    headers: dict | None = None,
    final_url: str = "",
    min_confidence: int = 40,
) -> bool:
    """Raccourci : True si un CMS connu est détecté avec confiance ≥ min_confidence."""
    result = detect_platform(html, headers, final_url)
    return result.platform is not None and result.confidence >= min_confidence
