"""Flow de discovery — à orchestrer via Prefect ou cron."""
import asyncio
from src.discovery.runner import run_discovery
from src.discovery.sources.osm import OSMSource
from src.discovery.sources.sirene import SIRENESource
from src.discovery.sources.base import DiscoveryQuery
from src.logging import get_logger, configure_logging

log = get_logger(__name__)

# Plan de discovery : (ville, catégorie)
DISCOVERY_PLAN: list[dict] = [
    {"city": "Toulouse", "category": "hairdresser"},
    {"city": "Toulouse", "category": "restaurant"},
    {"city": "Toulouse", "category": "bakery"},
    {"city": "Toulouse", "category": "cafe"},
    {"city": "Toulouse", "category": "beauty"},
    {"city": "Toulouse", "category": "florist"},
    {"city": "Toulouse", "category": "plumber"},
    {"city": "Toulouse", "category": "electrician"},
    {"city": "Lyon", "category": "hairdresser"},
    {"city": "Lyon", "category": "restaurant"},
    {"city": "Lyon", "category": "bakery"},
    {"city": "Bordeaux", "category": "hairdresser"},
    {"city": "Bordeaux", "category": "restaurant"},
]

SOURCES = [OSMSource(), SIRENESource()]


async def run_discovery_job(city: str, category: str) -> None:
    query = DiscoveryQuery(city=city, category=category)
    for source in SOURCES:
        try:
            stats = await run_discovery(source, query)
            log.info("flow.discovery.done", source=source.name, city=city, category=category, **stats)
        except Exception as exc:
            log.error("flow.discovery.error", source=source.name, city=city, category=category, error=str(exc))


async def run_all_discovery() -> None:
    configure_logging()
    log.info("flow.discovery.start", jobs=len(DISCOVERY_PLAN))
    for item in DISCOVERY_PLAN:
        await run_discovery_job(item["city"], item["category"])
    log.info("flow.discovery.complete")


if __name__ == "__main__":
    asyncio.run(run_all_discovery())
