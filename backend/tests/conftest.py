import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AUTO_INGEST", "false")
os.environ.setdefault("MODE", "testing")

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as client:
        yield client


@pytest.fixture(scope="session")
def db_available(client: TestClient) -> bool:
    response = client.get("/health/db")
    if response.status_code != 200:
        return False
    body = response.json()
    return body.get("database") == "connected"


@pytest.fixture
def require_db(db_available: bool):
    if not db_available:
        pytest.skip("PostgreSQL unavailable — run `docker compose up -d db` and migrate")
