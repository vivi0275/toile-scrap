"""Purge automatique des prospects non-convertis après la durée de rétention RGPD."""
from datetime import datetime, timezone, timedelta
from src import db
from src.config import settings
from src.logging import get_logger

log = get_logger(__name__)


async def purge_expired_prospects() -> int:
    """
    Supprime les prospects dont la date de découverte dépasse `retention_months`.
    Retourne le nombre de prospects supprimés.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.retention_months * 30)

    count = await db.fetchval(
        "SELECT count(*) FROM prospects WHERE discovered_at < $1",
        cutoff,
    )

    if count == 0:
        log.info("retention.purge_skipped", reason="nothing_to_purge")
        return 0

    await db.execute(
        "DELETE FROM prospects WHERE discovered_at < $1",
        cutoff,
    )

    log.info("retention.purge_done", deleted=count, cutoff=cutoff.isoformat())
    return count
