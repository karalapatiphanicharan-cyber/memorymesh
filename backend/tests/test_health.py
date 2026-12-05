"""Health endpoint tests: application state and database state are separate."""

from app.config import get_settings
from app.database.connection import database


def test_health_reports_application_and_database(api, mongo_db):
    response = api.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == get_settings().app_name
    assert body["version"] == get_settings().app_version
    assert body["database"]["connected"] is True
    assert body["database"]["database"] == get_settings().database_name
    assert body["database"]["latency_ms"] is not None


def test_health_reports_degraded_when_database_is_down(api, mongo_db):
    database.disconnect()

    response = api.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"]["connected"] is False
    assert body["database"]["error"]


def test_database_routes_return_503_when_disconnected(api, mongo_db):
    database.disconnect()

    response = api.get("/api/memories")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
