from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # DB
    database_url: str = "postgresql+asyncpg://agent:agent@localhost:5432/agent_detection"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Google Places
    google_places_api_key: str = ""
    google_places_enabled: bool = False

    # Overpass / OSM
    overpass_url: str = "https://overpass-api.de/api/interpreter"
    overpass_daily_limit: int = 500

    # SIRENE
    sirene_api_key: str = ""
    sirene_daily_limit: int = 1000

    # Nominatim
    nominatim_url: str = "https://nominatim.openstreetmap.org"
    nominatim_user_agent: str = "MarketplaceBot/1.0 (+https://tonsite.example/bot)"

    # HTTP scraping
    http_timeout_seconds: int = 8
    http_max_redirects: int = 5
    http_concurrency: int = 20
    http_rate_limit_per_host_seconds: float = 5.0
    bot_user_agent: str = "MarketplaceBot/1.0 (+https://tonsite.example/bot)"

    # Storage
    storage_backend: str = "local"
    storage_local_path: str = "/tmp/agent-detection-storage"
    s3_bucket: str = "prospects"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "eu-west-3"

    # Scoring
    min_prospect_score: int = 70

    # RGPD
    retention_months: int = 24

    # App
    env: str = "development"
    log_level: str = "INFO"


settings = Settings()
