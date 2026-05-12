"""Connecteur OpenStreetMap via Overpass API (licence ODbL)."""
from typing import AsyncIterator
import httpx
from src.config import settings
from src.logging import get_logger
from .base import DiscoverySource, DiscoveryQuery, RawBusiness

log = get_logger(__name__)

# Mapping catégorie métier → tags OSM
OSM_CATEGORY_TAGS: dict[str, list[dict[str, str]]] = {
    "hairdresser":   [{"amenity": "hairdresser"}],
    "restaurant":    [{"amenity": "restaurant"}],
    "bakery":        [{"shop": "bakery"}],
    "cafe":          [{"amenity": "cafe"}],
    "butcher":       [{"shop": "butcher"}],
    "florist":       [{"shop": "florist"}],
    "supermarket":   [{"shop": "supermarket"}],
    "pharmacy":      [{"amenity": "pharmacy"}],
    "car_repair":    [{"shop": "car_repair"}],
    "clothes":       [{"shop": "clothes"}],
    "beauty":        [{"shop": "beauty"}],
    "plumber":       [{"craft": "plumber"}],
    "electrician":   [{"craft": "electrician"}],
    "painter":       [{"craft": "painter"}],
    "carpenter":     [{"craft": "carpenter"}],
}


def _build_overpass_query(query: DiscoveryQuery) -> str:
    tags = OSM_CATEGORY_TAGS.get(query.category, [{"name": query.category}])

    if query.bbox:
        south, west, north, east = query.bbox
        area_filter = f"({south},{west},{north},{east})"
    else:
        # Recherche par nom de ville si pas de bbox
        area_filter = f'area["name"="{query.city}"]["admin_level"~"^[68]$"]->.a;'
        tag_parts = []
        for tag in tags:
            for k, v in tag.items():
                tag_parts.append(f'node["{k}"="{v}"](area.a);way["{k}"="{v}"](area.a);')
        return f"""
[out:json][timeout:30];
{area_filter}
(
  {''.join(tag_parts)}
);
out center tags;
""".strip()

    tag_parts = []
    for tag in tags:
        for k, v in tag.items():
            tag_parts.append(f'node["{k}"="{v}"]{area_filter};way["{k}"="{v}"]{area_filter};')

    return f"""
[out:json][timeout:30];
(
  {''.join(tag_parts)}
);
out center tags;
""".strip()


def _parse_element(elem: dict, source_name: str, category: str) -> RawBusiness | None:
    tags = elem.get("tags", {})
    name = tags.get("name")
    if not name:
        return None

    # Centre du nœud ou du way
    if elem["type"] == "node":
        lat = elem.get("lat")
        lng = elem.get("lon")
    else:
        center = elem.get("center", {})
        lat = center.get("lat")
        lng = center.get("lon")

    # Adresse reconstituée depuis les tags addr:*
    addr_parts = [
        tags.get("addr:housenumber", ""),
        tags.get("addr:street", ""),
        tags.get("addr:postcode", ""),
        tags.get("addr:city", ""),
    ]
    address_raw = " ".join(p for p in addr_parts if p).strip() or None

    return RawBusiness(
        source=source_name,
        source_id=f"osm:{elem['type']}/{elem['id']}",
        business_name=name,
        category=category,
        address_raw=address_raw,
        lat=lat,
        lng=lng,
        phone=tags.get("phone") or tags.get("contact:phone"),
        declared_website=tags.get("website") or tags.get("contact:website"),
        extra={
            "osm_id": elem["id"],
            "osm_type": elem["type"],
            "opening_hours": tags.get("opening_hours"),
            "email": tags.get("email") or tags.get("contact:email"),
        },
    )


class OSMSource(DiscoverySource):
    name = "osm"
    daily_limit = settings.overpass_daily_limit

    async def discover(self, query: DiscoveryQuery) -> AsyncIterator[RawBusiness]:
        overpass_query = _build_overpass_query(query)
        log.info("osm.query", city=query.city, category=query.category)

        async with httpx.AsyncClient(timeout=45.0) as client:
            try:
                resp = await client.post(
                    settings.overpass_url,
                    data={"data": overpass_query},
                    headers={"User-Agent": settings.bot_user_agent},
                )
                resp.raise_for_status()
            except httpx.HTTPError as exc:
                log.error("osm.http_error", error=str(exc))
                return

        data = resp.json()
        elements = data.get("elements", [])
        log.info("osm.raw_results", count=len(elements), city=query.city, category=query.category)

        for elem in elements:
            business = _parse_element(elem, self.name, query.category)
            if business:
                yield business
