"""Tests du connecteur OSM — avec mock HTTP."""
import json
import pytest
import respx
import httpx
from src.discovery.sources.osm import OSMSource, _parse_element, _build_overpass_query
from src.discovery.sources.base import DiscoveryQuery


FIXTURE_PATH = "tests/fixtures/osm_response.json"


class TestBuildOverpassQuery:
    def test_known_category_uses_amenity_tag(self):
        query = DiscoveryQuery(city="Toulouse", category="hairdresser")
        q = _build_overpass_query(query)
        assert "hairdresser" in q
        assert "amenity" in q

    def test_bbox_used_when_provided(self):
        query = DiscoveryQuery(
            city="Toulouse", category="restaurant",
            bbox=(43.55, 1.35, 43.65, 1.50)
        )
        q = _build_overpass_query(query)
        assert "43.55" in q
        assert "1.35" in q

    def test_city_area_used_without_bbox(self):
        query = DiscoveryQuery(city="Lyon", category="bakery")
        q = _build_overpass_query(query)
        assert "Lyon" in q
        assert "area" in q


class TestParseElement:
    def test_node_with_all_fields(self):
        elem = {
            "type": "node",
            "id": 123456,
            "lat": 43.6,
            "lon": 1.44,
            "tags": {
                "name": "Salon Julie",
                "phone": "05 61 00 00 00",
                "website": "https://salon-julie.fr",
                "addr:housenumber": "12",
                "addr:street": "Rue de la Paix",
                "addr:postcode": "31000",
                "addr:city": "Toulouse",
            },
        }
        b = _parse_element(elem, "osm", "hairdresser")
        assert b is not None
        assert b.business_name == "Salon Julie"
        assert b.lat == 43.6
        assert b.lng == 1.44
        assert b.phone == "05 61 00 00 00"
        assert b.declared_website == "https://salon-julie.fr"
        assert "31000" in (b.address_raw or "")

    def test_node_without_name_returns_none(self):
        elem = {"type": "node", "id": 1, "lat": 43.6, "lon": 1.44, "tags": {}}
        assert _parse_element(elem, "osm", "hairdresser") is None

    def test_way_uses_center(self):
        elem = {
            "type": "way",
            "id": 789,
            "center": {"lat": 48.85, "lon": 2.35},
            "tags": {"name": "Boulangerie du Centre"},
        }
        b = _parse_element(elem, "osm", "bakery")
        assert b is not None
        assert b.lat == 48.85
        assert b.lng == 2.35

    def test_source_id_format(self):
        elem = {"type": "node", "id": 999, "lat": 1.0, "lon": 2.0, "tags": {"name": "Test"}}
        b = _parse_element(elem, "osm", "cafe")
        assert b.source_id == "osm:node/999"


@respx.mock
@pytest.mark.asyncio
async def test_osm_discover_calls_overpass(tmp_path):
    fixture = {
        "elements": [
            {
                "type": "node",
                "id": 1,
                "lat": 43.6,
                "lon": 1.44,
                "tags": {"name": "Coiffeur Test", "phone": "0561000000"},
            }
        ]
    }
    respx.post("https://overpass-api.de/api/interpreter").mock(
        return_value=httpx.Response(200, json=fixture)
    )

    source = OSMSource()
    query = DiscoveryQuery(city="Toulouse", category="hairdresser")
    results = [b async for b in source.discover(query)]

    assert len(results) == 1
    assert results[0].business_name == "Coiffeur Test"
