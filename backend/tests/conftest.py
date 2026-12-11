import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

# Ensure backend/ is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///./test_gathercart.db"

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.main import app
from app.services.seed import ensure_default_categories

TEST_DB_URL = "sqlite:///./test_gathercart.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _drop_all_tables(engine):
    """Drop all tables with foreign keys disabled for SQLite."""
    print(">>> _drop_all_tables: Starting")
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys = OFF"))
        result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        tables = [row[0] for row in result]
        print(">>> _drop_all_tables: Found tables:", tables)
        for table in tables:
            conn.execute(text("DROP TABLE IF EXISTS " + table))
            print(">>> _drop_all_tables: Dropped " + table)
        conn.commit()
    print(">>> _drop_all_tables: Committed")
    # Verify
    with engine.connect() as conn:
        result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        remaining = [row[0] for row in result]
        print(">>> _drop_all_tables: Remaining tables:", remaining)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    print(">>> SETUP_TEST_DB: Starting")
    _drop_all_tables(engine)
    print(">>> SETUP_TEST_DB: Dropped tables")
    Base.metadata.create_all(bind=engine)
    print(">>> SETUP_TEST_DB: Created tables")
    with TestingSessionLocal() as db:
        ensure_default_categories(db)
    print(">>> SETUP_TEST_DB: Seeded categories")
    yield
    print(">>> SETUP_TEST_DB: Teardown")
    engine.dispose()
    try:
        if os.path.exists("./test_gathercart.db"):
            os.remove("./test_gathercart.db")
            print(">>> SETUP_TEST_DB: Removed db file")
    except PermissionError:
        print(">>> SETUP_TEST_DB: Permission error removing db file")
        pass


@pytest.fixture()
def db_session():
    with TestingSessionLocal() as db:
        yield db


@pytest.fixture()
def client():
    def _override_get_db():
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def mock_web_search():
    """Mock web search router to avoid network calls in tests."""
    from app.services.discovery.web_search.router import WebSearchRouter
    
    async def mock_search(self, queries, *, domains=None):
        return []
    
    with patch.object(WebSearchRouter, "search", mock_search):
        yield
