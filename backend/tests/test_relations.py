"""Relationship validation and CRUD."""

PAYLOAD = {
    "source_memory_id": "mem_01H8XQ2",
    "target_memory_id": "mem_02K4F91",
    "relation_type": "RELATED_TO",
}


def test_create_list_get_delete_relation(api, seeded_db):
    create = api.post("/api/relations", json=PAYLOAD)
    assert create.status_code == 201
    relation = create.json()
    assert relation["relation_id"].startswith("rel_")
    assert relation["relation_type"] == "RELATED_TO"

    listing = api.get("/api/relations", params={"source_memory_id": "mem_01H8XQ2", "target_memory_id": "mem_02K4F91"})
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    fetched = api.get(f"/api/relations/{relation['relation_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["target_memory_id"] == "mem_02K4F91"

    deleted = api.delete(f"/api/relations/{relation['relation_id']}")
    assert deleted.status_code == 200
    assert api.get(f"/api/relations/{relation['relation_id']}").status_code == 404


def test_duplicate_relation_is_rejected(api, seeded_db):
    first = api.post("/api/relations", json=PAYLOAD)
    assert first.status_code == 201

    duplicate = api.post("/api/relations", json=PAYLOAD)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "RELATION_EXISTS"


def test_unknown_memories_are_rejected(api, seeded_db):
    response = api.post(
        "/api/relations",
        json={
            "source_memory_id": "mem_MISSING",
            "target_memory_id": "mem_02K4F91",
            "relation_type": "RELATED_TO",
        },
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "MEMORY_NOT_FOUND"


def test_self_relation_is_rejected(api, seeded_db):
    response = api.post(
        "/api/relations",
        json={
            "source_memory_id": "mem_02K4F91",
            "target_memory_id": "mem_02K4F91",
            "relation_type": "RELATED_TO",
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "SELF_RELATION"


def test_invalid_relation_type_is_rejected(api, seeded_db):
    response = api.post(
        "/api/relations",
        json={**PAYLOAD, "relation_type": "FRIENDS_WITH"},
    )

    assert response.status_code == 422


def test_relation_not_found(api, seeded_db):
    response = api.get("/api/relations/rel_missing")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RELATION_NOT_FOUND"
