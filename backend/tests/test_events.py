"""Audit event listing, filtering and immutability."""


def test_list_events_is_chronological_and_paginated(api, seeded_db):
    response = api.get("/api/events", params={"limit": 10})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 32
    assert len(body["items"]) == 10
    timestamps = [item["timestamp"] for item in body["items"]]
    assert timestamps == sorted(timestamps, reverse=True)

    ascending = api.get("/api/events", params={"limit": 32, "sort": "asc"}).json()
    ascending_stamps = [item["timestamp"] for item in ascending["items"]]
    assert ascending_stamps == sorted(ascending_stamps)


def test_filter_by_type_memory_and_date(api, seeded_db):
    created = api.get("/api/events", params={"event_type": "CREATED", "limit": 100}).json()
    assert created["total"] > 0
    assert all(item["event_type"] == "CREATED" for item in created["items"])

    for_memory = api.get("/api/events", params={"memory_id": "mem_08F2M35"}).json()
    assert for_memory["total"] == 2
    assert {item["event_type"] for item in for_memory["items"]} == {"CREATED", "REPLACED"}

    by_date = api.get(
        "/api/events", params={"date_from": "2026-11-26", "date_to": "2026-11-26"}
    ).json()
    assert by_date["total"] == 1
    assert by_date["items"][0]["event_id"] == "evt_030"


def test_memory_events_subresource(api, seeded_db):
    response = api.get("/api/memories/mem_08F2M35/events")

    assert response.status_code == 200
    assert response.json()["total"] == 2

    missing = api.get("/api/memories/mem_missing/events")
    assert missing.status_code == 404


def test_get_event_and_missing_event(api, seeded_db):
    response = api.get("/api/events/evt_001")
    assert response.status_code == 200
    assert response.json()["memory_id"] == "mem_01H8XQ2"

    missing = api.get("/api/events/evt_missing")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_events_cannot_be_modified(api, seeded_db):
    assert api.put("/api/events/evt_001", json={"explanation": "rewritten"}).status_code == 405
    assert api.patch("/api/events/evt_001", json={"explanation": "rewritten"}).status_code == 405
    assert api.delete("/api/events/evt_001").status_code == 405
