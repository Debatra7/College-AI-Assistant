import os

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.db.base import Base
from app.db.session import get_db
from app.main import app

load_dotenv()

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")


def _postgres_available() -> bool:
    return TEST_DATABASE_URL.startswith("postgresql")


@pytest.fixture()
def test_env():
    if not _postgres_available():
        pytest.skip("Set TEST_DATABASE_URL to a disposable PostgreSQL database")
    engine = create_engine(TEST_DATABASE_URL)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    yield engine, factory
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def db_session(test_env):
    _, factory = test_env
    session = factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(test_env):
    _, factory = test_env
    session = factory()

    def override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    session.close()
