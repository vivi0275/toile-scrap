"""Flow de déduplication — exécuté en batch nocturne."""
import asyncio
from src.dedup.fuzzy import run_fuzzy_dedup
from src.logging import get_logger, configure_logging

log = get_logger(__name__)


async def run_dedup_job() -> None:
    configure_logging()
    log.info("flow.dedup.start")
    stats = await run_fuzzy_dedup()
    log.info("flow.dedup.complete", **stats)


if __name__ == "__main__":
    asyncio.run(run_dedup_job())
