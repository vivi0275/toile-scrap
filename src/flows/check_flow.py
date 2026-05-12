"""Flow de website check — exécuté toutes les 30 min sur les prospects en attente."""
import asyncio
from src.website_check.runner import run_check_batch
from src.logging import get_logger, configure_logging

log = get_logger(__name__)


async def run_check_job(batch_size: int = 100) -> None:
    configure_logging()
    log.info("flow.check.start", batch_size=batch_size)
    stats = await run_check_batch(batch_size=batch_size)
    log.info("flow.check.complete", **stats)


if __name__ == "__main__":
    asyncio.run(run_check_job())
