"""Normalisation et géocodage d'adresses via Nominatim (OpenStreetMap)."""
import httpx
from src.config import settings
from src.logging import get_logger

log = get_logger(__name__)


async def normalize_address(address_raw: str | None) -> dict | None:
    """
    Géocode une adresse brute via Nominatim.
    Retourne un dict normalisé ou None si l'adresse est introuvable.
    """
    if not address_raw or len(address_raw.strip()) < 5:
        return None

    params = {
        "q": address_raw,
        "format": "jsonv2",
        "limit": 1,
        "addressdetails": 1,
        "countrycodes": "fr",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{settings.nominatim_url}/search",
                params=params,
                headers={"User-Agent": settings.nominatim_user_agent},
            )
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        log.warning("normalize_address.http_error", error=str(exc), address=address_raw[:80])
        return None

    results = resp.json()
    if not results:
        return None

    r = results[0]
    addr = r.get("address", {})

    return {
        "street": _build_street(addr),
        "postal_code": addr.get("postcode"),
        "city": (
            addr.get("city")
            or addr.get("town")
            or addr.get("village")
            or addr.get("municipality")
        ),
        "country": addr.get("country_code", "fr").upper(),
        "lat": float(r["lat"]) if r.get("lat") else None,
        "lng": float(r["lon"]) if r.get("lon") else None,
        "display_name": r.get("display_name"),
    }


def _build_street(addr: dict) -> str | None:
    parts = [
        addr.get("house_number", ""),
        addr.get("road", "") or addr.get("pedestrian", "") or addr.get("path", ""),
    ]
    street = " ".join(p for p in parts if p).strip()
    return street or None
