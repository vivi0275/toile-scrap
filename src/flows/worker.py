"""Worker simple — point d'entrée Docker pour le conteneur worker."""
import asyncio
from src.logging import configure_logging, get_logger
from src.flows.discovery_flow import run_all_discovery

log = get_logger(__name__)


async def main() -> None:
    configure_logging()
    log.info("worker.starting")
    await run_all_discovery()
    log.info("worker.done")


if __name__ == "__main__":
    asyncio.run(main())
