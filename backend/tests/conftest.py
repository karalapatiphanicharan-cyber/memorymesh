"""Test fixtures.

Every test runs against an isolated in-memory MongoDB (mongomock). The real
Atlas database configured in ``.env`` is never touched by the suite.
"""

from __future__ import annotations

from typing import Iterator

import mongomock
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database.connection import database
from app.database.indexes import ensure_indexes
from app.database.seed import seed_database
from app.main import create_app

TEST_DATABASE = "memorymesh_test"


@pytest.fixture(autouse=True)
def no_embedding_downloads(monkeypatch):
    """Tests never download or run the real Sentence Transformer model."""
    monkeypatch.setattr(get_settings(), "embedding_enabled", False)


@pytest.fixture()
def mongo_db() -> Iterator:
    client = mongomock.MongoClient(tz_aware=True)
    db = client[TEST_DATABASE]
    ensure_indexes(db)
    database.attach(client, TEST_DATABASE)
    try:
        yield db
    finally:
        database.disconnect()


@pytest.fixture()
def seeded_db(mongo_db) -> Iterator:
    seed_database(mongo_db, force=True)
    yield mongo_db


@pytest.fixture()
def api() -> Iterator[TestClient]:
    # TestClient is used without the context manager: the production lifespan
    # would try to connect to Atlas. The mongo_db fixture attaches mongomock.
    client = TestClient(create_app())
    try:
        yield client
    finally:
        client.close()
