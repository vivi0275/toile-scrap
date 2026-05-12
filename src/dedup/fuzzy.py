"""Passe de déduplication fuzzy nocturne.

Compare les prospects partageant le même (postal_code, category) et fusionne
les doublons que le hash strict n'a pas capturés.

La fonction pure `is_fuzzy_match()` est séparée pour permettre les tests unitaires
sans base de données.
"""
import json
from rapidfuzz import fuzz
from src import db
from src.logging import get_logger

log = get_logger(__name__)

NAME_THRESHOLD = 88    # token_set_ratio minimum pour considérer deux noms identiques
ADDRESS_THRESHOLD = 85  # token_sort_ratio minimum pour les adresses


def is_fuzzy_match(
    name1: str,
    name2: str,
    addr1: dict | None = None,
    addr2: dict | None = None,
) -> tuple[bool, int, int]:
    """
    Fonction pure : compare deux prospects par nom et adresse normalisée.
    Retourne (is_match, name_score, addr_score).
    Testable sans base de données.
    """
    name_score = fuzz.token_set_ratio(name1 or "", name2 or "")
    addr_str1 = json.dumps(addr1 or {})
    addr_str2 = json.dumps(addr2 or {})
    addr_score = fuzz.token_sort_ratio(addr_str1, addr_str2)
    match = name_score >= NAME_THRESHOLD and addr_score >= ADDRESS_THRESHOLD
    return match, name_score, addr_score


async def run_fuzzy_dedup() -> dict:
    """Lance la passe fuzzy globale. Retourne des stats."""
    stats = {"compared": 0, "merged": 0}

    # Récupère les groupes (postal_code, category) avec au moins 2 prospects actifs
    groups = await db.fetch(
        """
        SELECT
            address_normalized->>'postal_code' AS postal_code,
            category
        FROM prospects
        WHERE is_excluded = FALSE
          AND address_normalized IS NOT NULL
        GROUP BY postal_code, category
        HAVING count(*) >= 2
        """
    )

    for group in groups:
        postal_code = group["postal_code"]
        category = group["category"]

        prospects = await db.fetch(
            """
            SELECT id, business_name, address_normalized, no_website_score,
                   phone_normalized, email
            FROM prospects
            WHERE address_normalized->>'postal_code' = $1
              AND category = $2
              AND is_excluded = FALSE
            ORDER BY no_website_score DESC NULLS LAST
            """,
            postal_code,
            category,
        )

        # Comparaison O(n²) dans chaque groupe — groupes petits en pratique
        seen_ids: set[str] = set()
        for i, p1 in enumerate(prospects):
            if str(p1["id"]) in seen_ids:
                continue
            for p2 in prospects[i + 1:]:
                if str(p2["id"]) in seen_ids:
                    continue

                stats["compared"] += 1

                match, name_score, addr_score = is_fuzzy_match(
                    p1["business_name"] or "",
                    p2["business_name"] or "",
                    p1["address_normalized"],
                    p2["address_normalized"],
                )

                if match:
                    # Garder p1 (meilleur score, ORDER BY ci-dessus), exclure p2
                    await db.execute(
                        """
                        UPDATE prospects
                        SET is_excluded = TRUE,
                            exclusion_reason = $1
                        WHERE id = $2
                        """,
                        f"duplicate_of:{p1['id']}",
                        p2["id"],
                    )
                    seen_ids.add(str(p2["id"]))
                    stats["merged"] += 1
                    log.info(
                        "dedup.fuzzy_merge",
                        kept=str(p1["id"]),
                        excluded=str(p2["id"]),
                        name_score=name_score,
                        addr_score=addr_score,
                    )

    log.info("dedup.fuzzy_done", **stats)
    return stats
