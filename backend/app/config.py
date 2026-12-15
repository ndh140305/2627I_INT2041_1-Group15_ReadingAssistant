from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STORAGE_ROOT = BACKEND_ROOT.parent / "data" / "uploads"


def _normalize_db_url(url: str) -> str:
    """Normalize a Supabase/Postgres URL for SQLAlchemy + psycopg and force TLS."""
    url = url.strip()
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix) :]
            break
    if "://" in url and "+psycopg" not in url.split("://", 1)[0]:
        scheme, _, rest = url.partition("://")
        url = f"{scheme}+psycopg://{rest}"
    if "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


class Settings(BaseSettings):
    """Runtime configuration; keys mirror docs/CONTRACTS/config.md."""

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/reading_assistant"
    # If set, overrides database_url (Supabase). Empty/unset => Docker Postgres is the base.
    supabase_db_url: str | None = None
    cors_origins: list[str] = ["http://localhost:5173"]

    # auth
    jwt_secret: str = "unemploymentlastboss"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = False
    cookie_domain: str | None = None

    # upload / ingest
    max_upload_mb: int = 25
    max_pages: int = 100
    max_paragraphs: int = 400
    max_generation_paragraphs: int = 60
    storage_root: Path = DEFAULT_STORAGE_ROOT
    job_timeout_minutes: int = 30

    # demo documents auto-provisioned for every user (data/seed)
    seed_enabled: bool = True
    seed_dir: Path = DEFAULT_STORAGE_ROOT.parent / "seed"

    # content generation
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash"
    ai_daily_call_limit: int = 25
    # Generate support content during ingest? Off by default: Gemini is slow and the
    # frontend fetches content lazily (POST /paragraphs/{id}/contents), so pre-generating
    # top-60 in the job only makes uploads appear to hang.
    ai_generate_in_ingest: bool = False
    ai_daily_paragraph_limit: int = 200
    citation_similarity_threshold: float = 0.72

    # adaptive scoring
    threshold_default: int = 4
    threshold_min: int = 3
    threshold_max: int = 8
    wpm_min: float = 120.0
    wpm_max: float = 350.0
    dwell_slow_ratio: float = 1.5
    dwell_very_slow_ratio: float = 3.0
    dwell_cap_ratio: float = 4.0

    # difficulty model
    difficulty_calibration_dir: Path = DEFAULT_STORAGE_ROOT.parent / "calibration"
    difficulty_encoder: str = "microsoft/deberta-v3-xsmall"
    torch_threads: int = 6

    # rate limiting
    login_rate_limit: str = "5/minute"
    upload_rate_limit: str = "10/hour"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def is_supabase(self) -> bool:
        return bool(self.supabase_db_url and self.supabase_db_url.strip())

    @property
    def resolved_database_url(self) -> str:
        if not self.is_supabase:
            return self.database_url
        return _normalize_db_url(self.supabase_db_url or "")

    @property
    def db_connect_args(self) -> dict:
        if self.is_supabase:
            # Supabase transaction pooler (pgbouncer) cannot use prepared statements.
            # psycopg: prepare_threshold=None disables them entirely (0 would prepare
            # immediately -> 'DuplicatePreparedStatement' errors through the pooler).
            return {"prepare_threshold": None}
        return {}

    def ensure_storage(self) -> None:
        Path(self.storage_root).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


def parse_rate_limit(value: str) -> tuple[int, int]:
    """Parse '5/minute' or '10/hour' into (limit, window_seconds)."""
    amount, _, unit = value.partition("/")
    limit = int(amount)
    seconds = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}[unit.strip()]
    return limit, seconds
