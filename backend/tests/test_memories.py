"""Memory CRUD, filtering, pagination, history and validation."""

from app.database.collections import MEMORY_HISTORY


def _create(api, **overrides):
    payload = {
        "subject": "User",
        "attribute": "Favorite tea",
        "value": "Earl Grey",
        "category": "Preferences",
        "context": "Stated during a break.",
        "confidence": 0.9,
        "source": "Manual entry",
        "valid_from": "2026-01-10T00:00:00Z",
        "valid_to": None,
    }
    payload.update(overrides)
    return api.post("/api/memories", json=payload)


def test_create_memory_writes_record_history_and_event(api, seeded_db):
    response = _create(api)

    assert response.status_code == 201
    body = response.json()
    assert body["memory_id"].startswith("mem_")
    assert body["status"] == "current"
    assert body["source_id"].startswith("src_")
    assert "_id" not in body
    assert body["valid_from"].startswith("2026-01-10")
    assert seeded_db["memories"].count_documents({"memory_id": body["memory_id"]}) == 1
    assert (
        seeded_db["memory_events"].count_documents(
            {"memory_id": body["memory_id"], "event_type": "CREATED"}
        )
        == 1
    )
    assert seeded_db[MEMORY_HISTORY].count_documents({"memory_id": body["memory_id"]}) == 1
    assert seeded_db["memory_sources"].count_documents({"source_id": body["source_id"]}) == 1


def test_list_memories_is_paginated(api, seeded_db):
    response = api.get("/api/memories", params={"page": 2, "limit": 5})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 29
    assert body["page"] == 2
    assert body["limit"] == 5
    assert body["pages"] == 6
    assert len(body["items"]) == 5


def test_search_and_filters(api, seeded_db):
    search = api.get("/api/memories", params={"search": "Berlin"}).json()
    assert search["total"] >= 1
    assert all(
        "berlin" in " ".join(
            [item["subject"], item["attribute"], item["value"], item["context"]]
        ).lower()
        for item in search["items"]
    )

    current = api.get("/api/memories", params={"status": "current", "limit": 100}).json()
    assert current["total"] == 21
    assert all(item["status"] == "current" for item in current["items"])

    personal = api.get(
        "/api/memories", params={"category": "Personal", "limit": 100}
    ).json()
    assert personal["total"] > 0
    assert all(item["category"] == "Personal" for item in personal["items"])

    conversations = api.get(
        "/api/memories", params={"source": "Conversation", "limit": 100}
    ).json()
    assert all(item["source"] == "Conversation" for item in conversations["items"])

    sorted_asc = api.get(
        "/api/memories",
        params={"sort_by": "attribute", "sort_order": "asc", "limit": 100},
    ).json()
    attributes = [item["attribute"] for item in sorted_asc["items"]]
    assert attributes == sorted(attributes)


def test_get_memory_and_missing_memory(api, seeded_db):
    response = api.get("/api/memories/mem_01H8XQ2")

    assert response.status_code == 200
    assert response.json()["value"] == "Alex Morgan"

    missing = api.get("/api/memories/mem_DOES_NOT_EXIST")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "MEMORY_NOT_FOUND"


def test_update_memory_preserves_previous_snapshot(api, seeded_db):
    response = api.put(
        "/api/memories/mem_15N1S84",
        json={"value": "Cappuccino", "confidence": 0.95},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["value"] == "Cappuccino"
    assert body["confidence"] == 0.95

    history = api.get("/api/memories/mem_15N1S84/history").json()
    assert history["memory"]["value"] == "Cappuccino"
    assert len(history["history"]) == 1
    entry = history["history"][0]
    assert entry["previous_data"]["value"] == "Flat white"
    assert entry["updated_data"]["value"] == "Cappuccino"

    events = api.get("/api/memories/mem_15N1S84/events").json()
    assert events["total"] >= 1
    assert any(event["event_type"] == "REPLACED" for event in events["items"])


def test_update_rejects_invalid_interval(api, seeded_db):
    response = api.put(
        "/api/memories/mem_01H8XQ2",
        json={
            "valid_from": "2026-05-01T00:00:00Z",
            "valid_to": "2026-01-01T00:00:00Z",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_archive_is_soft_and_idempotent(api, seeded_db):
    relations_before = seeded_db["memory_relations"].count_documents(
        {"$or": [{"source_memory_id": "mem_02K4F91"}, {"target_memory_id": "mem_02K4F91"}]}
    )

    response = api.delete("/api/memories/mem_02K4F91")

    assert response.status_code == 200
    assert response.json()["success"] is True
    stored = api.get("/api/memories/mem_02K4F91")
    assert stored.status_code == 200
    assert stored.json()["status"] == "archived"
    assert stored.json()["valid_to"] is not None
    assert seeded_db["memory_relations"].count_documents(
        {"$or": [{"source_memory_id": "mem_02K4F91"}, {"target_memory_id": "mem_02K4F91"}]}
    ) == relations_before
    assert (
        seeded_db["memory_events"].count_documents(
            {"memory_id": "mem_02K4F91", "event_type": "ARCHIVED"}
        )
        == 1
    )

    again = api.delete("/api/memories/mem_02K4F91")
    assert again.status_code == 200


def test_memory_stats(api, seeded_db):
    response = api.get("/api/memories/stats")

    assert response.status_code == 200
    assert response.json() == {
        "total": 29,
        "current": 21,
        "historical": 4,
        "disputed": 2,
        "archived": 2,
    }


def test_invalid_payloads_are_rejected(api, seeded_db):
    empty_subject = _create(api, subject="   ")
    assert empty_subject.status_code == 422
    assert empty_subject.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_confidence = _create(api, confidence=1.4)
    assert bad_confidence.status_code == 422

    reversed_interval = _create(
        api,
        valid_from="2026-02-01T00:00:00Z",
        valid_to="2026-01-01T00:00:00Z",
    )
    assert reversed_interval.status_code == 422

    unknown_field = _create(api, unexpected="value")
    assert unknown_field.status_code == 422

    bad_status = _create(api, status="deleted")
    assert bad_status.status_code == 422

    empty_update = api.put("/api/memories/mem_01H8XQ2", json={})
    assert empty_update.status_code == 422


def test_limit_is_bounded(api, seeded_db):
    response = api.get("/api/memories", params={"limit": 5000})

    assert response.status_code == 200
    assert response.json()["limit"] == 100
