"""Orchestrateur du pipeline website check complet.

Pipeline :
  A. Domaine déclaré ?    → no_domain
  B. DNS                  → dns_failed
  C. HTTP GET             → http_error | skipped_by_robots
  D. Analyse contenu      → placeholder | broken | social_only | active

Pour chaque prospect traité : mise à jour en base + audit log + screenshot si nécessaire.
"""
import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from src import db
from src.config import settings
from src.logging import get_logger
from src.scoring import compute_score
from src.website_check.dns_check import check_dns, extract_hostname
from src.website_check.http_check import http_check
from src.website_check.heuristics import analyze_html
from src.website_check.platform_detector import is_known_cms
from src.website_check.screenshot import capture, should_capture

log = get_logger(__name__)

# Pool de threads pour les appels DNS synchrones
_dns_executor = ThreadPoolExecutor(max_workers=10, thread_name_prefix="dns")


async def _dns_check_async(url: str):
    """Exécute check_dns (sync) dans un thread pour ne pas bloquer asyncio."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(_dns_executor, check_dns, url)


def _derive_status_from_http_error(http_result) -> str:
    if http_result.skipped_by_robots:
        return "skipped_by_robots"
    return "http_error"


def _derive_status_from_content(
    heuristic,
    final_url: str,
    html: str = "",
    response_headers: dict | None = None,
) -> str:
    if heuristic.is_social_redirect:
        return "social_only"
    if heuristic.is_known_platform:
        return "active"
    if heuristic.is_placeholder:
        # Distingue placeholder (site vide/en construction) de broken (parking)
        if any("parking_registrar" in p for p in heuristic.matched_patterns):
            return "broken"
        return "placeholder"
    # Détection CMS sur domaine custom (Sprint 3)
    if is_known_cms(html=html, headers=response_headers, final_url=final_url):
        return "active"
    return "active"


async def check_prospect(
    prospect_id: str,
    declared_website: str | None,
    quality_flags: dict,
    discovered_at: datetime | None,
    social_profiles: dict | None,
) -> dict:
    """
    Exécute le pipeline complet sur un prospect.
    Retourne le dict d'évidence + le statut final.
    """
    now = datetime.now(timezone.utc)

    evidence: dict = {
        "checked_at": now.isoformat(),
        "declared_website": declared_website,
        "dns": {"resolved": None, "error": None},
        "http": {
            "final_url": None,
            "status_code": None,
            "tls_error": None,
            "response_time_ms": None,
            "html_size_bytes": None,
        },
        "content_signals": {
            "title": None,
            "is_placeholder": None,
            "matched_patterns": [],
        },
        "screenshot_path": None,
        "raw_html_path": None,
    }

    # ── Étape A : domaine déclaré ? ──────────────────────────────────────────
    if not declared_website or not declared_website.strip():
        return {"status": "no_domain", "evidence": evidence}

    # ── Étape B : DNS ────────────────────────────────────────────────────────
    dns_result = await _dns_check_async(declared_website)
    evidence["dns"]["resolved"] = dns_result.resolved
    evidence["dns"]["error"] = dns_result.error

    if not dns_result.resolved:
        return {"status": "dns_failed", "evidence": evidence}

    # ── Étape C : HTTP ───────────────────────────────────────────────────────
    http_result = await http_check(declared_website)
    evidence["http"]["final_url"] = http_result.final_url
    evidence["http"]["status_code"] = http_result.status_code
    evidence["http"]["tls_error"] = http_result.tls_error
    evidence["http"]["response_time_ms"] = http_result.response_time_ms
    evidence["http"]["html_size_bytes"] = http_result.html_size_bytes

    if not http_result.success:
        status = _derive_status_from_http_error(http_result)
        return {"status": status, "evidence": evidence}

    # ── Étape D : analyse contenu ────────────────────────────────────────────
    heuristic = analyze_html(
        html=http_result.html or "",
        final_url=http_result.final_url or declared_website,
        html_size_bytes=http_result.html_size_bytes,
    )
    evidence["content_signals"]["is_placeholder"] = heuristic.is_placeholder
    evidence["content_signals"]["matched_patterns"] = heuristic.matched_patterns

    status = _derive_status_from_content(
        heuristic,
        final_url=http_result.final_url or "",
        html=http_result.html or "",
    )

    # ── Screenshot (statuts incertains seulement) ────────────────────────────
    if should_capture(status):
        shots = await capture(prospect_id, http_result.final_url or declared_website)
        evidence["screenshot_path"] = shots.get("screenshot_path")
        evidence["raw_html_path"] = shots.get("raw_html_path")

    return {"status": status, "evidence": evidence}


async def _update_prospect(
    prospect_id: str,
    status: str,
    evidence: dict,
    score: int,
    should_exclude: bool,
) -> None:
    await db.execute(
        """
        UPDATE prospects SET
            website_status     = $1,
            website_evidence   = $2::jsonb,
            no_website_score   = $3,
            last_checked_at    = now(),
            is_excluded        = CASE WHEN $4 THEN TRUE ELSE is_excluded END,
            exclusion_reason   = CASE WHEN $4 THEN 'active_website' ELSE exclusion_reason END
        WHERE id = $5::uuid
        """,
        status,
        json.dumps(evidence),
        score,
        should_exclude,
        prospect_id,
    )


async def _log_audit(prospect_id: str, status: str, duration_ms: int, error: str | None) -> None:
    await db.execute(
        """
        INSERT INTO audit_log (prospect_id, stage, source, action, duration_ms, payload, error)
        VALUES ($1::uuid, 'website_check', 'http', $2, $3, '{}'::jsonb, $4)
        """,
        prospect_id,
        status,
        duration_ms,
        error,
    )


async def run_check_batch(batch_size: int = 100) -> dict:
    """
    Traite un batch de prospects sans website_check (last_checked_at IS NULL).
    Retourne des statistiques d'exécution.
    """
    rows = await db.fetch(
        """
        SELECT id, declared_website, quality_flags, discovered_at, social_profiles
        FROM prospects
        WHERE last_checked_at IS NULL
          AND is_excluded = FALSE
        ORDER BY discovered_at ASC
        LIMIT $1
        """,
        batch_size,
    )

    stats: dict = {
        "processed": 0,
        "no_domain": 0,
        "dns_failed": 0,
        "http_error": 0,
        "placeholder": 0,
        "broken": 0,
        "social_only": 0,
        "active": 0,
        "skipped_by_robots": 0,
        "errors": 0,
    }

    # Sémaphore pour limiter la concurrence globale
    sem = asyncio.Semaphore(settings.http_concurrency)

    async def process_one(row) -> None:
        async with sem:
            prospect_id = str(row["id"])
            t0 = time.monotonic()
            try:
                result = await check_prospect(
                    prospect_id=prospect_id,
                    declared_website=row["declared_website"],
                    quality_flags=row["quality_flags"] or {},
                    discovered_at=row["discovered_at"],
                    social_profiles=row["social_profiles"] or {},
                )
            except Exception as exc:
                log.error("check_batch.error", prospect_id=prospect_id, error=str(exc))
                stats["errors"] += 1
                return

            elapsed_ms = int((time.monotonic() - t0) * 1000)
            status = result["status"]
            evidence = result["evidence"]

            qf = row["quality_flags"] or {}
            score = compute_score(
                website_status=status,
                has_screenshot=bool(evidence.get("screenshot_path")),
                has_phone=qf.get("has_phone", False),
                has_address=qf.get("has_address", False),
                has_category=qf.get("has_category", False),
                discovered_at=row["discovered_at"],
                social_profiles=row["social_profiles"] or {},
            )

            should_exclude = status == "active"

            await _update_prospect(prospect_id, status, evidence, score, should_exclude)
            await _log_audit(prospect_id, status, elapsed_ms, evidence.get("http", {}).get("tls_error"))

            stats["processed"] += 1
            stats[status] = stats.get(status, 0) + 1

            log.info(
                "check.done",
                prospect_id=prospect_id,
                status=status,
                score=score,
                duration_ms=elapsed_ms,
            )

    await asyncio.gather(*[process_one(row) for row in rows])

    log.info("check_batch.complete", **stats)
    return stats
