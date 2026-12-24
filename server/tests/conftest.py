import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from chatbot.settings import get_settings
from chatbot.store import create_schema, get_engine

ADMIN_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/postgres"
TEST_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/docs_test"


@pytest.fixture
def test_db(monkeypatch):
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text("DROP DATABASE IF EXISTS docs_test WITH (FORCE)"))
            conn.execute(text("CREATE DATABASE docs_test"))
    except OperationalError:
        pytest.skip("Postgres is not running: docker compose up -d --wait")

    monkeypatch.setenv("DATABASE_URL", TEST_URL)
    monkeypatch.setenv("OPENROUTER_API_KEY_PERSONAL", "not-used")
    get_settings.cache_clear()
    get_engine.cache_clear()
    create_schema()
    yield
    get_settings.cache_clear()
    get_engine.cache_clear()
    with admin.connect() as conn:
        conn.execute(text("DROP DATABASE docs_test WITH (FORCE)"))
