import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters-123456")
os.environ.setdefault("AUTO_CREATE_TABLES", "false")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.security import hash_password
from app.database.session import Base, get_db
from app.main import app
from app.models.user import User


@pytest.fixture(autouse=True)
def _no_real_llm(monkeypatch):
    monkeypatch.setattr(settings, "ollama_enabled", False)
    monkeypatch.setattr(settings, "gemini_api_key", None)


@pytest.fixture()
def test_context(tmp_path, monkeypatch):
    monkeypatch.setattr(
        settings,
        "langgraph_checkpoint_path",
        str(tmp_path / "langgraph-checkpoints.sqlite"),
    )
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test-database.sqlite3'}",
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def create_user(session_factory, email: str, role: str) -> User:
    db = session_factory()
    try:
        user = User(
            email=email,
            full_name=f"{role.title()} User",
            hashed_password=hash_password("StrongTestPassword123!"),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()
