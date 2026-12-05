"""Phase 8 production controls: probes, status, middleware and configuration."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.database.connection import database
from app.main import create_app


def test_liveness_is_independent_of_the_database(api, mongo_db):
    database.disconnect()

    response = api.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == get_settings().app_version


def test_readiness_reports_dependencies(api, mongo_db):
    response = api.get("/ready")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"]["connected"] is True
    assert isinstance(body["timestamp"], str)


def test_readiness_returns_503_when_database_is_down(api, mongo_db):
    database.disconnect()

    response = api.get("/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["database"]["connected"] is False


def test_system_status_is_safe_and_reports_capabilities(api, mongo_db):
    response = api.get("/api/system/status")

    assert response.status_code == 200
    body = response.json()
    assert body["api"]["status"] == "ok"
    assert body["database"]["connected"] is True
    assert body["mode"] in {"full", "degraded"}
    assert body["capabilities"]["memory_crud"] is True
    # The test fixture disables embeddings; that must be visible.
    assert body["embeddings"]["available"] is False
    assert body["capabilities"]["semantic_search"] is False
    assert body["embeddings"]["loaded"] is False

    serialized = response.text.lower()
    for secret in ("mongodb://", "mongodb+srv", "password", "c:\\", "/home/", "traceback"):
        assert secret not in serialized


def test_security_headers_and_request_id(api, mongo_db):
    response = api.get("/api/memories", headers={"X-Request-ID": "client-request-123"})

    assert response.headers["X-Request-ID"] == "client-request-123"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Cache-Control"] == "no-store"
    assert float(response.headers["X-Response-Time-ms"]) >= 0


def test_invalid_request_id_is_replaced(api, mongo_db):
    response = api.get("/api/memories", headers={"X-Request-ID": "bad id with spaces"})

    assert response.headers["X-Request-ID"].startswith("req_")


def test_request_body_limit_returns_413(mongo_db, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_request_bytes", 64)
    client = TestClient(create_app())

    response = client.post(
        "/api/memories",
        json={
            "subject": "User",
            "attribute": "Location",
            "value": "x" * 200,
            "category": "Personal",
        },
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "REQUEST_TOO_LARGE"
    assert response.headers["X-Request-ID"].startswith("req_")


def test_rate_limit_returns_429_with_retry_after(mongo_db, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_requests", 2)
    client = TestClient(create_app())

    assert client.get("/api/memories").status_code == 200
    assert client.get("/api/memories").status_code == 200
    limited = client.get("/api/memories")

    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMITED"
    assert int(limited.headers["Retry-After"]) >= 1
    assert limited.headers["X-Request-ID"].startswith("req_")


def test_cors_allows_configured_origin_and_rejects_others(api, mongo_db):
    allowed = api.options(
        "/api/memories",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    rejected = api.options(
        "/api/memories",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-origin" not in rejected.headers


def test_openapi_documents_health_and_system_routes(api, mongo_db):
    response = api.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/health" in paths
    assert "/ready" in paths
    assert "/api/system/status" in paths
    assert paths["/api/chat/{conversation_id}/message"]["post"]["summary"]


def test_production_requires_database_and_explicit_origins():
    with pytest.raises(RuntimeError) as error:
        Settings(
            environment="production",
            mongodb_uri="",
            cors_origins="",
            frontend_url="",
            frontend_urls="",
        ).validate_runtime()

    assert "MONGODB_URI" in str(error.value)
    assert "CORS_ORIGINS" in str(error.value)


def test_production_rejects_wildcard_cors():
    with pytest.raises(RuntimeError) as error:
        Settings(
            environment="production",
            mongodb_uri="mongodb://127.0.0.1:27017",
            cors_origins="*",
            frontend_url="",
            frontend_urls="",
        ).validate_runtime()

    assert "Wildcard CORS" in str(error.value)


def test_development_configuration_warns_instead_of_failing():
    warnings = Settings(
        environment="development",
        mongodb_uri="",
        cors_origins="",
        frontend_url="",
        frontend_urls="",
    ).validate_runtime()

    assert warnings
    assert any("MONGODB_URI" in warning for warning in warnings)
