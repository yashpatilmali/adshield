"""Settings come from environment variables (optionally from backend/.env)."""
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = BACKEND_DIR.parent / "frontend" / "dist"

load_dotenv(BACKEND_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    ai_provider: str
    ai_timeout: float
    database_path: Path
    max_upload_bytes: int
    cors_origins: tuple[str, ...]
    link_intel_provider: str
    google_safe_browsing_api_key: str
    link_check_timeout_seconds: float
    link_check_max_urls: int
    link_content_inspection: bool
    link_fetch_checks: bool


@lru_cache
def get_settings() -> Settings:
    database = Path(os.getenv("DATABASE_PATH", "data/adshield.db"))
    if not database.is_absolute():
        database = BACKEND_DIR / database
    origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        ai_provider=os.getenv("AI_PROVIDER", "gemini").strip().lower(),
        ai_timeout=float(os.getenv("AI_TIMEOUT_SECONDS", "20")),
        database_path=database,
        max_upload_bytes=int(float(os.getenv("MAX_UPLOAD_MB", "8")) * 1024 * 1024),
        cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
        link_intel_provider=os.getenv("LINK_INTEL_PROVIDER", "none").strip().lower(),
        google_safe_browsing_api_key=os.getenv("GOOGLE_SAFE_BROWSING_API_KEY", "").strip(),
        link_check_timeout_seconds=float(os.getenv("LINK_CHECK_TIMEOUT_SECONDS", "8")),
        link_check_max_urls=max(1, int(os.getenv("LINK_CHECK_MAX_URLS", "5"))),
        link_content_inspection=os.getenv("LINK_CONTENT_INSPECTION", "off").strip().lower() in {"1", "true", "on", "yes"},
        link_fetch_checks=os.getenv("LINK_FETCH_CHECKS", "off").strip().lower() in {"1", "true", "on", "yes"},
    )
