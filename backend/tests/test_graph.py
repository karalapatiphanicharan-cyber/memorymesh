"""Graph projection: shape, counts, filters and edge integrity."""


def test_graph_contains_stored_nodes_and_edges(api, seeded_db):
    response = api.get("/api/graph")

    assert response.status_code == 200
    body = response.json()

    memory_nodes = [node for node in body["nodes"] if node["type"] == "memory"]
    entity_nodes = [node for node in body["nodes"] if node["type"] == "entity"]
    conflict_nodes = [node for node in body["nodes"] if node["type"] == "conflict"]

    assert len(memory_nodes) == 29
    assert len(entity_nodes) == 3
    assert len(conflict_nodes) == 2
    assert len(body["nodes"]) == 34
    assert len(body["edges"]) == 53

    for node in body["nodes"]:
        assert node["position"]["x"] >= 0
        assert node["position"]["y"] >= 0
        assert node["data"]["label"]

    memory_node = next(node for node in memory_nodes if node["id"] == "mem_02K4F91")
    assert memory_node["data"]["kind"] == "memory"
    assert memory_node["data"]["memoryId"] == "mem_02K4F91"
    assert memory_node["data"]["value"] == "Berlin, Germany"
    assert memory_node["data"]["updatedAt"]

    node_ids = {node["id"] for node in body["nodes"]}
    for edge in body["edges"]:
        assert edge["source"] in node_ids
        assert edge["target"] in node_ids
        assert edge["id"]
        assert "relation_type" in edge

    labels = {edge["label"] for edge in body["edges"]}
    assert {"Supersedes", "Contradicts", "Updates", "Conflicts"} <= labels


def test_graph_filters_by_category_and_status(api, seeded_db):
    personal = api.get("/api/graph", params={"category": "Personal"}).json()
    personal_memories = [node for node in personal["nodes"] if node["type"] == "memory"]
    assert personal_memories
    assert all(node["data"]["category"] == "Personal" for node in personal_memories)
    node_ids = {node["id"] for node in personal["nodes"]}
    assert all(edge["source"] in node_ids for edge in personal["edges"])
    assert all(edge["target"] in node_ids for edge in personal["edges"])

    current = api.get("/api/graph", params={"status": "current"}).json()
    current_memories = [node for node in current["nodes"] if node["type"] == "memory"]
    assert len(current_memories) == 21
    assert all(node["data"]["status"] == "current" for node in current_memories)


def test_graph_reflects_new_relationships(api, seeded_db):
    api.post(
        "/api/relations",
        json={
            "source_memory_id": "mem_01H8XQ2",
            "target_memory_id": "mem_02K4F91",
            "relation_type": "RELATED_TO",
        },
    )

    graph = api.get("/api/graph").json()
    matches = [
        edge
        for edge in graph["edges"]
        if edge["source"] == "mem_01H8XQ2" and edge["target"] == "mem_02K4F91"
    ]
    assert len(matches) == 1
    assert matches[0]["label"] == "Related"
