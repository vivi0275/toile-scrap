"""Orchestre la discovery : récupère les RawBusiness, les insère en base après checks opt-out."""
import asyncio
import time
from datetime import datetime, timezone

import structlog

from src import db
from src.compliance.opt_out import is_opted_out
from src.dedup.anti_fp import evaluate_exclusion
from src.dedup.hash import compute_dedup_hash
from src.enrichment.normalize_phone import normalize_phone
from src.logging import get_logger
from .sources.base import DiscoveryQuery, DiscoverySource, RawBusiness

log = get_logger(__name__)


async def _check_quota(source: str) -> bool:
    row = await db.fetchrow(
        "SELECT requests_today, daily_limit FROM source_quota WHERE source = $1", source
    )
    if not row:
        return True
    return row["requests_today"] < row["daily_limit"]


async def _increment_quota(source: str, count: int = 1) -> None:
    await db.execute(
        """
        UPDATE source_quota
        SET requests_today = requests_today + $1
        WHERE source = $2
        """,
        count,
        source,
    )


async def _upsert_prospect(raw: RawBusiness) -> str | None:
    """Insère ou ignore (dedup) le prospect. Retourne l'UUID si inséré, None si doublon."""
    phone_e164 = normalize_phone(raw.phone) if raw.phone else None

    dedup_hash = compute_dedup_hash(
        business_name=raw.business_name,
        phone=phone_e164 or raw.phone or "",
        postal_code=(raw.extra or {}).get("postal_code", ""),
    )

    if await is_opted_out(phone=phone_e164, dedup_hash=dedup_hash):
        log.info("discovery.opt_out_skip", business=raw.business_name)
        return None

    # Anti-faux positifs — vérification avant insertion
    is_excluded, exclusion_reason = evaluate_exclusion(
        category=raw.category,
        phone=raw.phone,
        address_raw=raw.address_raw,
        declared_website=raw.declared_website,
    )

    quality_flags = {
        "has_phone": bool(raw.phone),
        "has_address": bool(raw.address_raw),
        "has_website_declared": bool(raw.declared_website),
        "has_category": bool(raw.category),
    }

    try:
        prospect_id = await db.fetchval(
            """
            INSERT INTO prospects (
                business_name, category, address_raw, lat, lng,
                phone, phone_normalized,
                declared_website, source, source_url, source_id,
                dedup_hash, quality_flags, discovered_at,
                is_excluded, exclusion_reason
            ) VALUES (
                $1, $2, $3, $4, $5,
                $6, $7,
                $8, $9, $10, $11,
                $12, $13::jsonb, $14,
                $15, $16
            )
            ON CONFLICT (dedup_hash) DO NOTHING
            RETURNING id
            """,
            raw.business_name,
            raw.category,
            raw.address_raw,
            raw.lat,
            raw.lng,
            raw.phone,
            phone_e164,
            raw.declared_website,
            raw.source,
            None,  # source_url — enrichi plus tard
            raw.source_id,
            dedup_hash,
            str(quality_flags).replace("'", '"').replace("True", "true").replace("False", "false"),
            datetime.now(timezone.utc),
            is_excluded,
            exclusion_reason,
        )
    except Exception as exc:
        log.error("discovery.insert_error", error=str(exc), business=raw.business_name)
        return None

    return str(prospect_id) if prospect_id else None


async def _log_audit(
    stage: str,
    source: str,
    action: str,
    prospect_id: str | None = None,
    duration_ms: int | None = None,
    payload: dict | None = None,
    error: str | None = None,
) -> None:
    import json
    await db.execute(
        """
        INSERT INTO audit_log (prospect_id, stage, source, action, duration_ms, payload, error)
        VALUES ($1::uuid, $2, $3, $4, $5, $6::jsonb, $7)
        """,
        prospect_id,
        stage,
        source,
        action,
        duration_ms,
        json.dumps(payload or {}),
        error,
    )


async def run_discovery(source: DiscoverySource, query: DiscoveryQuery) -> dict:
    """Lance la discovery pour une (source, query) donnée. Retourne des stats."""
    if not await _check_quota(source.name):
        log.warning("discovery.quota_exceeded", source=source.name)
        return {"skipped": True, "reason": "quota_exceeded"}

    stats = {"fetched": 0, "inserted": 0, "dedup_skipped": 0, "opt_out_skipped": 0, "errors": 0}
    start = time.monotonic()

    async for raw in source.discover(query):
        stats["fetched"] += 1
        t0 = time.monotonic()

        prospect_id = await _upsert_prospect(raw)
        elapsed = int((time.monotonic() - t0) * 1000)

        if prospect_id:
            stats["inserted"] += 1
            await _log_audit(
                "discovery", source.name, "fetched",
                prospect_id=prospect_id,
                duration_ms=elapsed,
                payload={"city": query.city, "category": query.category},
            )
        else:
            stats["dedup_skipped"] += 1

    await _increment_quota(source.name, stats["fetched"])

    total_ms = int((time.monotonic() - start) * 1000)
    log.info(
        "discovery.run_complete",
        source=source.name,
        city=query.city,
        category=query.category,
        duration_ms=total_ms,
        **stats,
    )
    return stats
