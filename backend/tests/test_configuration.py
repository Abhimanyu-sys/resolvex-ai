from app.core.config import Settings


def test_render_postgres_urls_use_psycopg_driver():
    settings = Settings(jwt_secret_key="x" * 64, database_url="postgresql://user:pass@host/db")
    assert settings.database_url == "postgresql+psycopg://user:pass@host/db"


def test_legacy_postgres_urls_use_psycopg_driver():
    settings = Settings(jwt_secret_key="x" * 64, database_url="postgres://user:pass@host/db")
    assert settings.database_url == "postgresql+psycopg://user:pass@host/db"


def test_checkpoint_backend_defaults_to_sqlite():
    settings = Settings(jwt_secret_key="x" * 64)
    assert settings.langgraph_checkpoint_backend == "sqlite"


def test_checkpoint_backend_accepts_postgres():
    settings = Settings(jwt_secret_key="x" * 64, langgraph_checkpoint_backend="POSTGRES")
    assert settings.langgraph_checkpoint_backend == "postgres"


def test_checkpoint_backend_rejects_unknown_value():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(jwt_secret_key="x" * 64, langgraph_checkpoint_backend="redis")
