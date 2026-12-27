"""Configuration read from environment variables (no secrets in the code)."""
import os


def normalize_database_url(url):
    """Hosting providers hand out postgres:// URLs; SQLAlchemy needs the driver name."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def load_config():
    production = os.environ.get("APP_ENV") == "production"
    secret = os.environ.get("SECRET_KEY")
    if production and not secret:
        raise RuntimeError("SECRET_KEY must be set in production")

    url = os.environ.get("DATABASE_URL") or "sqlite:///campus_events.db"
    return {
        "SECRET_KEY": secret or "dev-only-insecure-key",
        "SQLALCHEMY_DATABASE_URI": normalize_database_url(url),
        "GOOGLE_SITE_VERIFICATION": os.environ.get("GOOGLE_SITE_VERIFICATION", ""),
        "APP_TIMEZONE": os.environ.get("APP_TIMEZONE", "Asia/Tehran"),
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": production,
    }
