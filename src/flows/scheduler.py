"""Scheduler simple (sans Prefect) — cron-like avec APScheduler.

Pour la production, remplacer par un vrai flow Prefect ou Dagster.
"""
import asyncio
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from src.flows.discovery_flow import run_all_discovery
from src.flows.dedup_flow import run_dedup_job
from src.flows.check_flow import run_check_job
from src.compliance.retention import purge_expired_prospects
from src.logging import configure_logging, get_logger

log = get_logger(__name__)


async def reset_quotas() -> None:
    from src import db
    await db.execute(
        "UPDATE source_quota SET requests_today = 0, reset_at = now() + INTERVAL '1 day'"
    )
    log.info("quota.reset")


def create_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")

    # Discovery : quotidien à 06:00 UTC
    scheduler.add_job(
        run_all_discovery,
        CronTrigger(hour=6, minute=0),
        id="discovery_daily",
        name="Discovery OSM + SIRENE",
        max_instances=1,
        misfire_grace_time=3600,
    )

    # Website check : toutes les 30 min
    scheduler.add_job(
        run_check_job,
        "interval",
        minutes=30,
        id="website_check_pending",
        name="Website check — prospects en attente",
        max_instances=1,
    )

    # Website check stale : hebdomadaire dimanche 04:00 UTC
    scheduler.add_job(
        lambda: run_check_job(batch_size=500),
        CronTrigger(day_of_week="sun", hour=4, minute=0),
        id="website_check_stale",
        name="Website check — refresh prospects > 60j",
        max_instances=1,
    )

    # Dédup fuzzy : quotidien à 02:00 UTC
    scheduler.add_job(
        run_dedup_job,
        CronTrigger(hour=2, minute=0),
        id="dedup_nightly",
        name="Fuzzy dedup pass",
        max_instances=1,
    )

    # Reset quotas : quotidien à 00:00 UTC
    scheduler.add_job(
        reset_quotas,
        CronTrigger(hour=0, minute=0),
        id="quota_reset",
        name="Reset source quotas",
    )

    # Purge RGPD : mensuel, 1er du mois à 03:00 UTC
    scheduler.add_job(
        purge_expired_prospects,
        CronTrigger(day=1, hour=3, minute=0),
        id="retention_purge",
        name="RGPD retention purge",
    )

    return scheduler


async def main() -> None:
    configure_logging()
    log.info("scheduler.starting")
    scheduler = create_scheduler()
    scheduler.start()
    log.info("scheduler.running", jobs=len(scheduler.get_jobs()))

    try:
        while True:
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        log.info("scheduler.stopped")


if __name__ == "__main__":
    asyncio.run(main())
