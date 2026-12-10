"""Pytest fixtures providing an isolated, freshly seeded SQLite database per test."""

from collections.abc import Generator
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

import app.main as main_module
from app.db.base import Base, get_db
from app.db.seed import seed_database


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    """Create an isolated temporary SQLite database seeded with test fixtures."""
    db_file = tmp_path / "test_portal.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    with TestingSession() as session:
        seed_database(session)
        yield session

    engine.dispose()


@pytest.fixture()
def client(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient wired to the isolated test database."""
    monkeypatch.setattr(main_module, "ensure_seeded", lambda: {"seeded": 0})

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    main_module.app.dependency_overrides[get_db] = _override_get_db
    with TestClient(main_module.app) as test_client:
        yield test_client
    main_module.app.dependency_overrides.clear()
