from app.core.config import Settings


def test_render_postgres_urls_use_psycopg_driver():
    settings = Settings(jwt_secret_key="x" * 64, database_url="postgresql://user:pass@host/db")
    assert settings.database_url == "postgresql+psycopg://user:pass@host/db"


def test_legacy_postgres_urls_use_psycopg_driver():
    settings = Settings(jwt_secret_key="x" * 64, database_url="postgres://user:pass@host/db")
    assert settings.database_url == "postgresql+psycopg://user:pass@host/db"
