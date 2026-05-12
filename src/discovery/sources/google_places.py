"""Connecteur Google Places API — désactivé par défaut.

ATTENTION : Lire et respecter les TOS Google Maps Platform avant d'activer.
Ne pas stocker durablement les données Places hors usage défini par les TOS.
Activer via GOOGLE_PLACES_ENABLED=true dans .env.

Voir docs/sources_compliance.md pour l'évaluation juridique.
"""
from typing import AsyncIterator
import httpx
from src.config import settings
from src.logging import get_logger
from .base import DiscoverySource, DiscoveryQuery, RawBusiness

log = get_logger(__name__)

PLACES_BASE_URL = "https://maps.googleapis.com/maps/api/place"

CATEGORY_TO_PLACE_TYPE: dict[str, str] = {
    "hairdresser":   "hair_care",
    "restaurant":    "restaurant",
    "bakery":        "bakery",
    "cafe":          "cafe",
    "pharmacy":      "pharmacy",
    "car_repair":    "car_repair",
    "clothes":       "clothing_store",
    "beauty":        "beauty_salon",
    "florist":       "florist",
    "plumber":       "plumber",
    "electrician":   "electrician",
    "painter":       "painter",
    "carpenter":     "general_contractor",
}


class GooglePlacesSource(DiscoverySource):
    name = "google_places"
    daily_limit = 200  # Très conservateur pour contrôler les coûts (~17€/1000 Place Details)

    async def discover(self, query: DiscoveryQuery) -> AsyncIterator[RawBusiness]:
        if not settings.google_places_enabled:
            log.info("google_places.disabled")
            return
        if not settings.google_places_api_key:
            log.warning("google_places.no_api_key")
            return

        place_type = CATEGORY_TO_PLACE_TYPE.get(query.category, "establishment")
        log.info("google_places.query", city=query.city, category=query.category, type=place_type)

        params: dict = {
            "query": f"{query.category} {query.city}",
            "type": place_type,
            "key": settings.google_places_api_key,
            "language": "fr",
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            while True:
                try:
                    resp = await client.get(f"{PLACES_BASE_URL}/textsearch/json", params=params)
                    resp.raise_for_status()
                except httpx.HTTPError as exc:
                    log.error("google_places.http_error", error=str(exc))
                    break

                data = resp.json()
                if data.get("status") not in ("OK", "ZERO_RESULTS"):
                    log.error("google_places.api_error", status=data.get("status"))
                    break

                for place in data.get("results", []):
                    yield _parse_place(place, query.category)

                next_page_token = data.get("next_page_token")
                if not next_page_token:
                    break
                params = {"pagetoken": next_page_token, "key": settings.google_places_api_key}


def _parse_place(place: dict, category: str) -> RawBusiness:
    return RawBusiness(
        source="google_places",
        source_id=place.get("place_id"),
        business_name=place.get("name", ""),
        category=category,
        address_raw=place.get("formatted_address"),
        lat=place.get("geometry", {}).get("location", {}).get("lat"),
        lng=place.get("geometry", {}).get("location", {}).get("lng"),
        declared_website=None,  # Nécessite un appel Place Details séparé
        extra={
            "google_place_id": place.get("place_id"),
            "types": place.get("types", []),
            "rating": place.get("rating"),
            "user_ratings_total": place.get("user_ratings_total"),
        },
    )
