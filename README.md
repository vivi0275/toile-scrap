# Agent Détection — Entreprises sans site web

Pipeline batch d'identification automatisée d'entreprises locales sans site web fonctionnel, destiné à alimenter une marketplace mettant en relation entrepreneurs locaux et développeurs freelances.

## Architecture

```
Discovery (OSM, SIRENE)
    → Enrichment (normalisation tel/adresse)
        → Website Check (DNS, HTTP, heuristiques)
            → Dedup & Scoring
                → Prospects DB
```

## Stack

- Python 3.11+, asyncpg, httpx, playwright, selectolax, dnspython
- PostgreSQL 15, Redis 7
- Orchestration : APScheduler (dev) / Prefect (prod)

## Démarrage rapide

```bash
cp .env.example .env
# Éditer .env (clé SIRENE optionnelle pour le départ)

docker-compose up -d

# Lancer une discovery manuelle (Toulouse, coiffeurs)
docker-compose exec worker python -c "
import asyncio
from src.flows.discovery_flow import run_discovery_job
asyncio.run(run_discovery_job('Toulouse', 'hairdresser'))
"
```

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## Structure

```
src/
├── config.py                  # Settings (pydantic-settings)
├── db.py                      # Pool asyncpg
├── scoring.py                 # Score No-Website Confidence
├── discovery/
│   ├── runner.py              # Orchestration discovery → DB
│   └── sources/
│       ├── base.py            # Interface DiscoverySource
│       ├── osm.py             # Connecteur Overpass API (ODbL)
│       ├── sirene.py          # Connecteur API SIRENE (INSEE)
│       └── google_places.py   # Connecteur Google Places (désactivé)
├── enrichment/
│   ├── normalize_phone.py     # E.164 via phonenumbers
│   ├── normalize_address.py   # Géocodage Nominatim
│   └── email_extract.py       # Emails génériques uniquement (RGPD)
├── website_check/
│   ├── heuristics.py          # Détection placeholder/parking/social
│   ├── dns_check.py           # (Sprint 2)
│   ├── http_check.py          # (Sprint 2)
│   └── screenshot.py          # (Sprint 4 — Playwright)
├── dedup/
│   ├── hash.py                # SHA-256 déterministe
│   └── fuzzy.py               # Fuzzy matching RapidFuzz nocturne
├── compliance/
│   ├── opt_out.py             # Liste opposition + suppression RGPD
│   └── retention.py           # Purge après 24 mois
└── flows/
    ├── discovery_flow.py      # Job discovery
    ├── dedup_flow.py          # Job dédup
    ├── scheduler.py           # Scheduler APScheduler
    └── worker.py              # Entrypoint Docker worker
```

## Conformité

- **RGPD** : voir `docs/rgpd_notes.md`
- **Sources** : voir `docs/sources_compliance.md`
- Emails nominatifs jamais collectés
- `robots.txt` respecté systématiquement
- Opt-out vérifié à chaque insertion
- Purge automatique après 24 mois

## Roadmap

| Sprint | Contenu |
|---|---|
| ✅ Sprint 1 | Fondations : DB, OSM, SIRENE, normalisation, dedup hash, scoring, compliance |
| Sprint 2 | Website check : DNS, HTTP, heuristiques complètes, tests sur fixtures |
| Sprint 3 | Dédup fuzzy, anti-faux positifs, plateformes connues |
| Sprint 4 | Screenshots Playwright, orchestration Prefect, throttling Redis token bucket |
| Sprint 5 | Endpoint admin RGPD, dashboard Streamlit/Metabase, validation critères |
| Sprint 6+ | Google Places (si décision business), enrichissement social |
