import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.pool import StaticPool

# Base directory paths
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent.parent
INSTANCE_DIR = PROJECT_ROOT / "instance"

# Load local .env if present (never overrides already-set environment variables)
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _resolve_database_uri() -> str:
    raw = os.environ.get("DATABASE_URL", "").strip().strip('"').strip("'")
    if raw:
        if raw.startswith("postgres://"):
            return "postgresql://" + raw[len("postgres://"):]
        return raw
    return f"sqlite:///{INSTANCE_DIR / 'trademind.db'}"


def _build_engine_options(db_uri: str) -> dict:
    if db_uri.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False}}
    return {"pool_pre_ping": True}


def _parse_cors_origins(raw: str) -> list[str]:
    origins: list[str] = []
    for entry in raw.split(","):
        cleaned = entry.strip().rstrip("/")
        if not cleaned:
            continue
        if cleaned == "*" or cleaned.startswith("http://") or cleaned.startswith("https://"):
            origins.append(cleaned)
        else:
            origins.append(f"https://{cleaned}")
    return origins


class Config:
    """Base configuration for TradeMind."""
    SECRET_KEY = os.environ.get("SECRET_KEY", "trademind-dev-secret-key-change-in-production")

    # Database Configuration (defaults to SQLite in instance/, supports PostgreSQL via DATABASE_URL)
    SQLALCHEMY_DATABASE_URI = _resolve_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = _build_engine_options(SQLALCHEMY_DATABASE_URI)

    # API & Platform Metadata
    APP_NAME = "TradeMind"
    APP_VERSION = "0.1.0"
    PHASE = "Phase 9: Flask API & Database Integration"
    API_PREFIX = "/api/v1"

    # CORS Configuration
    CORS_ORIGINS = _parse_cors_origins(os.environ.get("CORS_ORIGINS", "*"))
    
    # Background Worker Limits
    MAX_BACKTEST_WORKERS = int(os.environ.get("MAX_BACKTEST_WORKERS", "2"))
    
    # Storage Paths
    DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
    DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
    MODELS_DIR = PROJECT_ROOT / "models"
    NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"
    
    # Real-Time Market Data Provider Configuration (Phase 11A)
    # Default to mock simulator if live Kite credentials are not present in environment
    _default_realtime_provider = "kite" if os.environ.get("KITE_API_KEY") else "mock"
    REALTIME_PROVIDER = os.environ.get("REALTIME_PROVIDER", _default_realtime_provider)
    KITE_API_KEY = os.environ.get("KITE_API_KEY")
    KITE_ACCESS_TOKEN = os.environ.get("KITE_ACCESS_TOKEN")
    REALTIME_MAX_SUBSCRIPTIONS = int(os.environ.get("REALTIME_MAX_SUBSCRIPTIONS", "50"))
    REALTIME_STALE_TIMEOUT_SECONDS = float(os.environ.get("REALTIME_STALE_TIMEOUT_SECONDS", "15.0"))
    REALTIME_RECONNECT_MAX_RETRIES = int(os.environ.get("REALTIME_RECONNECT_MAX_RETRIES", "5"))

    # Firebase Authentication Configuration (Phase 2)
    FIREBASE_PROJECT_ID = os.environ.get("FIREBASE_PROJECT_ID", "trademind-7ad93")
    FIREBASE_CREDENTIALS_PATH = os.environ.get("FIREBASE_CREDENTIALS_PATH")
    FIREBASE_CREDENTIALS_JSON = os.environ.get("FIREBASE_CREDENTIALS_JSON")
    FIREBASE_CHECK_REVOKED = os.environ.get("FIREBASE_CHECK_REVOKED", "true").lower() in ("1", "true", "yes")
    _default_api_auth = "true" if (
        FIREBASE_CREDENTIALS_PATH
        or FIREBASE_CREDENTIALS_JSON
        or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        or FIREBASE_PROJECT_ID
    ) else "false"
    API_AUTH_REQUIRED = os.environ.get("API_AUTH_REQUIRED", _default_api_auth).lower() in ("1", "true", "yes")


class DevelopmentConfig(Config):
    """Development environment configuration."""
    DEBUG = True
    TESTING = False
    ENV = "development"


class TestingConfig(Config):
    """Testing environment configuration."""
    DEBUG = False
    TESTING = True
    ENV = "testing"
    API_AUTH_REQUIRED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "poolclass": StaticPool,
        "connect_args": {"check_same_thread": False},
    }


class ProductionConfig(Config):
    """Production environment configuration."""
    DEBUG = False
    TESTING = False
    ENV = "production"
    API_AUTH_REQUIRED = True
    # Ensure a robust secret key in production
    SECRET_KEY = os.environ.get("SECRET_KEY")
    CORS_ORIGINS = _parse_cors_origins(os.environ.get("CORS_ORIGINS", ""))


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
