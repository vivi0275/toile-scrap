"""Connecteur API SIRENE (INSEE) — données ouvertes entreprises françaises.

Documentation officielle : https://api.insee.fr/catalogue/
Nécessite une clé API obtenue sur api.insee.fr (gratuit).
"""
from typing import AsyncIterator
import httpx
from src.config import settings
from src.logging import get_logger
from .base import DiscoverySource, DiscoveryQuery, RawBusiness

log = get_logger(__name__)

SIRENE_BASE_URL = "https://api.insee.fr/api-sirene/3.11"

# Mapping catégorie → codes NAF ciblés (liste non exhaustive, à enrichir)
CATEGORY_TO_NAF: dict[str, list[str]] = {
    "hairdresser":   ["9602A"],
    "restaurant":    ["5610A", "5610C", "5630Z"],
    "bakery":        ["1071A", "1071B", "1071C", "1071D"],
    "cafe":          ["5630Z", "5610B"],
    "butcher":       ["4722Z"],
    "florist":       ["4776Z"],
    "pharmacy":      ["4773Z"],
    "car_repair":    ["4520A", "4520B"],
    "clothes":       ["4771Z"],
    "beauty":        ["9602B"],
    "plumber":       ["4322A"],
    "electrician":   ["4321A"],
    "painter":       ["4334Z"],
    "carpenter":     ["4332A"],
}


def _build_sirene_query(query: DiscoveryQuery) -> dict:
    naf_codes = CATEGORY_TO_NAF.get(query.category, [])
    filters = [f'commune:"{_city_to_code(query.city)}"', 'etatAdministratifEtablissement:"A"']
    if naf_codes:
        naf_filter = " OR ".join(f'activitePrincipaleEtablissement:"{c}"' for c in naf_codes)
        filters.append(f"({naf_filter})")

    return {
        "q": " AND ".join(filters),
        "nombre": 100,
        "champs": ",".join([
            "siret", "siren", "denominationUniteLegale",
            "nomUsageUniteLegale", "prenom1UniteLegale",
            "activitePrincipaleEtablissement", "libelleActivitePrincipaleEtablissement",
            "numeroVoieEtablissement", "typeVoieEtablissement", "libelleVoieEtablissement",
            "codePostalEtablissement", "libelleCommuneEtablissement",
            "latitude", "longitude",
        ]),
    }


def _city_to_code(city_name: str) -> str:
    # Mapping simplifié ville → code commune INSEE
    # À remplacer par une vraie lookup table ou geocoder
    KNOWN: dict[str, str] = {
        "toulouse": "31555",
        "paris": "75056",
        "lyon": "69123",
        "marseille": "13055",
        "bordeaux": "33063",
        "lille": "59350",
        "nantes": "44109",
        "strasbourg": "67482",
        "montpellier": "34172",
        "nice": "06088",
    }
    return KNOWN.get(city_name.lower(), city_name)


def _parse_sirene_record(record: dict, category: str) -> RawBusiness | None:
    etab = record.get("periodesEtablissement", [{}])[0]
    ul = record.get("uniteLegale", {})

    name = (
        ul.get("denominationUniteLegale")
        or f"{ul.get('prenom1UniteLegale', '')} {ul.get('nomUsageUniteLegale', '')}".strip()
    )
    if not name:
        return None

    addr_parts = [
        record.get("numeroVoieEtablissement", ""),
        record.get("typeVoieEtablissement", ""),
        record.get("libelleVoieEtablissement", ""),
        record.get("codePostalEtablissement", ""),
        record.get("libelleCommuneEtablissement", ""),
    ]
    address_raw = " ".join(p for p in addr_parts if p).strip() or None

    lat = record.get("latitude")
    lng = record.get("longitude")

    return RawBusiness(
        source="sirene",
        source_id=record.get("siret"),
        business_name=name,
        category=category,
        address_raw=address_raw,
        lat=float(lat) if lat else None,
        lng=float(lng) if lng else None,
        phone=None,  # SIRENE ne fournit pas de téléphone
        declared_website=None,  # SIRENE ne fournit pas de site web
        extra={
            "siren": record.get("siren"),
            "siret": record.get("siret"),
            "naf_code": etab.get("activitePrincipaleEtablissement"),
            "naf_label": etab.get("libelleActivitePrincipaleEtablissement"),
            "postal_code": record.get("codePostalEtablissement"),
        },
    )


class SIRENESource(DiscoverySource):
    name = "sirene"
    daily_limit = settings.sirene_daily_limit

    async def discover(self, query: DiscoveryQuery) -> AsyncIterator[RawBusiness]:
        if not settings.sirene_api_key:
            log.warning("sirene.no_api_key")
            return

        params = _build_sirene_query(query)
        headers = {
            "X-INSEE-Api-Key-Integration": settings.sirene_api_key,
            "Accept": "application/json",
            "User-Agent": settings.bot_user_agent,
        }

        cursor = "*"
        fetched = 0

        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                if cursor != "*":
                    params["curseur"] = cursor

                log.info("sirene.query", city=query.city, category=query.category, cursor=cursor)
                try:
                    resp = await client.get(
                        f"{SIRENE_BASE_URL}/siret",
                        params=params,
                        headers=headers,
                    )
                    resp.raise_for_status()
                except httpx.HTTPError as exc:
                    log.error("sirene.http_error", error=str(exc))
                    break

                data = resp.json()
                records = data.get("etablissements", [])

                for rec in records:
                    business = _parse_sirene_record(rec, query.category)
                    if business:
                        fetched += 1
                        yield business

                next_cursor = data.get("header", {}).get("curseurSuivant")
                if not next_cursor or next_cursor == cursor or not records:
                    break
                cursor = next_cursor

        log.info("sirene.done", city=query.city, category=query.category, total=fetched)
