"""Gestion de la liste d'opposition (opt-out) — RGPD art. 21."""
from src import db
from src.logging import get_logger

log = get_logger(__name__)


async def is_opted_out(
    email: str | None = None,
    phone: str | None = None,
    dedup_hash: str | None = None,
) -> bool:
    """Retourne True si le prospect est dans la liste d'opposition."""
    checks = []
    params = []

    if email:
        checks.append(f"email = ${len(params) + 1}")
        params.append(email.lower())

    if phone:
        checks.append(f"phone_normalized = ${len(params) + 1}")
        params.append(phone)

    if dedup_hash:
        checks.append(f"dedup_hash = ${len(params) + 1}")
        params.append(dedup_hash)

    if not checks:
        return False

    query = f"SELECT 1 FROM opt_out WHERE {' OR '.join(checks)} LIMIT 1"
    result = await db.fetchval(query, *params)
    return result is not None


async def add_opt_out(
    email: str | None = None,
    phone: str | None = None,
    dedup_hash: str | None = None,
    reason: str = "manual_request",
) -> None:
    """Ajoute une entrée dans la liste d'opposition."""
    await db.execute(
        """
        INSERT INTO opt_out (email, phone_normalized, dedup_hash, reason)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT DO NOTHING
        """,
        email.lower() if email else None,
        phone,
        dedup_hash,
        reason,
    )
    log.info("opt_out.added", email=email, phone=phone, reason=reason)


async def delete_prospect_on_request(prospect_id: str, requester_info: str = "") -> bool:
    """
    Supprime un prospect sur demande RGPD (droit d'effacement, art. 17).
    Ajoute son hash dans opt_out pour prévenir la réinsertion.
    Retourne True si trouvé et supprimé.
    """
    import json

    row = await db.fetchrow(
        "SELECT id, dedup_hash, phone_normalized, email FROM prospects WHERE id = $1::uuid",
        prospect_id,
    )
    if not row:
        log.warning("gdpr.delete.not_found", prospect_id=prospect_id)
        return False

    # Bloquer la réinsertion
    await add_opt_out(
        email=row["email"],
        phone=row["phone_normalized"],
        dedup_hash=row["dedup_hash"],
        reason="gdpr_erasure_request",
    )

    await db.execute("DELETE FROM prospects WHERE id = $1::uuid", prospect_id)

    # Log immuable de l'action (séparé de l'audit classique, ne référence plus le prospect supprimé)
    await db.execute(
        """
        INSERT INTO audit_log (stage, source, action, payload)
        VALUES ('compliance', 'admin', 'gdpr_erasure', $1::jsonb)
        """,
        json.dumps({"prospect_id": prospect_id, "requester": requester_info}),
    )

    log.info("gdpr.delete.done", prospect_id=prospect_id, requester=requester_info)
    return True
