"""Conflict records and reviewer decisions."""


def test_list_and_stats(api, seeded_db):
    listing = api.get("/api/conflicts", params={"limit": 100})
    assert listing.status_code == 200
    assert listing.json()["total"] == 6

    pending = api.get("/api/conflicts", params={"status": "pending"}).json()
    assert pending["total"] == 1
    assert pending["items"][0]["conflict_id"] == "cf_01"

    stats = api.get("/api/conflicts/stats").json()
    assert stats == {
        "total": 6,
        "pending": 1,
        "resolved": 3,
        "disputed": 1,
        "rejected": 1,
    }


def test_create_conflict_records_audit_event(api, seeded_db):
    payload = {
        "old_memory_id": "mem_16P5B67",
        "new_memory_id": "mem_08F2M35",
        "conflict_type": "contradiction",
        "explanation": "Test conflict created through the API.",
        "suggested_action": "COEXIST",
        "confidence": 0.71,
    }

    response = api.post("/api/conflicts", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["conflict_id"].startswith("cf_")
    assert body["status"] == "pending"
    assert body["detected_at"] == body["created_at"]
    assert body["confidence"] == 0.71
    assert (
        seeded_db["memory_events"].count_documents(
            {"memory_id": "mem_08F2M35", "event_type": "CONFLICT_DETECTED"}
        )
        >= 1
    )

    duplicate = api.post("/api/conflicts", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "CONFLICT_EXISTS"


def test_create_conflict_validates_memories_and_self_reference(api, seeded_db):
    missing = api.post(
        "/api/conflicts",
        json={
            "old_memory_id": "mem_MISSING",
            "new_memory_id": "mem_02K4F91",
            "conflict_type": "contradiction",
            "explanation": "Missing memory",
        },
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "MEMORY_NOT_FOUND"

    self_conflict = api.post(
        "/api/conflicts",
        json={
            "old_memory_id": "mem_02K4F91",
            "new_memory_id": "mem_02K4F91",
            "conflict_type": "contradiction",
            "explanation": "Same memory",
        },
    )
    assert self_conflict.status_code == 422


def test_resolve_replace_updates_memories_and_history(api, seeded_db):
    response = api.patch(
        "/api/conflicts/cf_01",
        json={"action": "resolve", "resolution": "REPLACE", "note": "Accepted."},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["conflict"]["status"] == "resolved"
    assert body["conflict"]["resolution"] == "REPLACE"
    assert body["conflict"]["reviewed_by"] == "reviewer"
    assert body["conflict"]["resolved_at"] is not None
    assert set(body["affected_memory_ids"]) == {"mem_20U4K18", "mem_27B4J15"}

    old = api.get("/api/memories/mem_20U4K18").json()
    new = api.get("/api/memories/mem_27B4J15").json()
    assert old["status"] == "historical"
    assert old["valid_to"] is not None
    assert new["status"] == "current"
    assert new["valid_to"] is None

    assert seeded_db["memory_relations"].count_documents(
        {
            "source_memory_id": "mem_27B4J15",
            "target_memory_id": "mem_20U4K18",
            "relation_type": "SUPERSEDES",
        }
    ) == 1
    assert seeded_db["memory_events"].count_documents(
        {"memory_id": "mem_27B4J15", "event_type": "CONFLICT_RESOLVED"}
    ) >= 1
    history = api.get("/api/memories/mem_20U4K18/history").json()
    assert any(entry["change_type"] == "REPLACED" for entry in history["history"])


def test_dispute_keeps_conflict_open(api, seeded_db):
    response = api.patch("/api/conflicts/cf_02", json={"action": "dispute"})

    assert response.status_code == 200
    body = response.json()
    assert body["conflict"]["status"] == "disputed"
    assert body["conflict"]["resolved_at"] is None
    assert api.get("/api/memories/mem_28C6K02").json()["status"] == "disputed"


def test_reject_archives_incoming_memory(api, seeded_db):
    response = api.patch(
        "/api/conflicts/cf_02",
        json={"action": "reject", "note": "Not credible."},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["conflict"]["status"] == "rejected"
    assert body["conflict"]["resolution"] == "REJECT"
    incoming = api.get("/api/memories/mem_28C6K02").json()
    assert incoming["status"] == "archived"
    assert incoming["valid_to"] is not None


def test_closed_conflict_cannot_be_changed(api, seeded_db):
    response = api.patch("/api/conflicts/cf_03", json={"action": "dispute"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT_STATE_INVALID"


def test_resolution_is_required_for_resolve(api, seeded_db):
    response = api.patch("/api/conflicts/cf_02", json={"action": "resolve"})

    assert response.status_code == 422


def test_conflict_not_found(api, seeded_db):
    response = api.get("/api/conflicts/cf_missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CONFLICT_NOT_FOUND"
