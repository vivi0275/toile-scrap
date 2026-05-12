-- Migration 0001 — Schéma initial

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ─── prospects ────────────────────────────────────────────────────────────────

CREATE TABLE prospects (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Identité
    business_name       TEXT NOT NULL,
    legal_name          TEXT,
    siren               TEXT,
    category            TEXT,
    naf_code            TEXT,

    -- Localisation
    address_raw         TEXT,
    address_normalized  JSONB,
    lat                 NUMERIC(9,6),
    lng                 NUMERIC(9,6),

    -- Coordonnées
    phone               TEXT,
    phone_normalized    TEXT,
    email               TEXT,
    email_source        TEXT CHECK (email_source IN ('public_listing', 'social', NULL)),

    -- Présence en ligne
    declared_website    TEXT,
    social_profiles     JSONB DEFAULT '{}',

    -- Résultat website check
    website_status      TEXT CHECK (website_status IN (
                            'no_domain', 'dns_failed', 'http_error',
                            'placeholder', 'broken', 'social_only',
                            'active', 'skipped_by_robots', NULL
                        )),
    website_evidence    JSONB DEFAULT '{}',
    no_website_score    SMALLINT CHECK (no_website_score BETWEEN 0 AND 100),

    -- Méta
    source              TEXT NOT NULL,
    source_url          TEXT,
    source_id           TEXT,
    discovered_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_checked_at     TIMESTAMPTZ,

    -- Qualité
    dedup_hash          TEXT NOT NULL,
    quality_flags       JSONB DEFAULT '{}',
    is_excluded         BOOLEAN NOT NULL DEFAULT FALSE,
    exclusion_reason    TEXT
);

CREATE UNIQUE INDEX idx_prospects_dedup   ON prospects(dedup_hash);
CREATE INDEX idx_prospects_score          ON prospects(no_website_score DESC) WHERE is_excluded = FALSE;
CREATE INDEX idx_prospects_city           ON prospects((address_normalized->>'city'));
CREATE INDEX idx_prospects_status         ON prospects(website_status) WHERE is_excluded = FALSE;
CREATE INDEX idx_prospects_unchecked      ON prospects(discovered_at) WHERE last_checked_at IS NULL AND is_excluded = FALSE;

-- ─── audit_log ────────────────────────────────────────────────────────────────

CREATE TABLE audit_log (
    id              BIGSERIAL PRIMARY KEY,
    prospect_id     UUID REFERENCES prospects(id) ON DELETE SET NULL,
    stage           TEXT NOT NULL CHECK (stage IN ('discovery', 'enrichment', 'website_check', 'dedup', 'compliance')),
    source          TEXT,
    action          TEXT NOT NULL,
    http_status     INT,
    duration_ms     INT,
    payload         JSONB DEFAULT '{}',
    error           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_audit_prospect    ON audit_log(prospect_id);
CREATE INDEX idx_audit_stage_time  ON audit_log(stage, created_at DESC);

-- ─── source_quota ─────────────────────────────────────────────────────────────

CREATE TABLE source_quota (
    source          TEXT PRIMARY KEY,
    requests_today  INT NOT NULL DEFAULT 0,
    daily_limit     INT NOT NULL,
    reset_at        TIMESTAMPTZ NOT NULL
);

INSERT INTO source_quota (source, daily_limit, reset_at) VALUES
    ('osm',           500,  now() + INTERVAL '1 day'),
    ('sirene',        1000, now() + INTERVAL '1 day'),
    ('google_places', 0,    now() + INTERVAL '1 day');

-- ─── opt_out ──────────────────────────────────────────────────────────────────

CREATE TABLE opt_out (
    id              BIGSERIAL PRIMARY KEY,
    email           TEXT,
    phone_normalized TEXT,
    dedup_hash      TEXT,
    reason          TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX idx_opt_out_email  ON opt_out(email) WHERE email IS NOT NULL;
CREATE UNIQUE INDEX idx_opt_out_phone  ON opt_out(phone_normalized) WHERE phone_normalized IS NOT NULL;
CREATE UNIQUE INDEX idx_opt_out_hash   ON opt_out(dedup_hash) WHERE dedup_hash IS NOT NULL;
