"""Dashboard analytics computed from MongoDB."""


def test_dashboard_counts_match_seeded_data(api, seeded_db):
    response = api.get("/api/analytics/dashboard")

    assert response.status_code == 200
    body = response.json()
    assert body["total_memories"] == 29
    assert body["current_memories"] == 21
    assert body["historical_memories"] == 4
    assert body["disputed_memories"] == 2
    assert body["archived_memories"] == 2
    assert body["total_conflicts"] == 6
    assert body["pending_conflicts"] == 1
    assert body["resolved_conflicts"] == 3


def test_dashboard_distributions_and_activity(api, seeded_db):
    body = api.get("/api/analytics/dashboard").json()

    categories = body["category_distribution"]
    assert len(categories) == 10
    assert sum(item["count"] for item in categories) == 29
    statuses = body["status_distribution"]
    assert sum(item["count"] for item in statuses) == 29
    assert {item["status"] for item in statuses} == {
        "current",
        "historical",
        "disputed",
        "archived",
    }

    activity = body["seven_day_activity"]
    assert len(activity) == 7
    assert activity == sorted(activity, key=lambda item: item["date"])

    assert len(body["recent_activity"]) <= 5
    assert len(body["recent_memories"]) == 5
    assert body["recent_memories"][0]["memory_id"]


def test_dashboard_is_empty_not_hardcoded(api, mongo_db):
    body = api.get("/api/analytics/dashboard").json()

    assert body["total_memories"] == 0
    assert body["current_memories"] == 0
    assert body["total_conflicts"] == 0
    assert sum(item["count"] for item in body["category_distribution"]) == 0
    assert len(body["seven_day_activity"]) == 7
    assert all(point["created"] == 0 and point["updated"] == 0 for point in body["seven_day_activity"])
    assert body["recent_activity"] == []
    assert body["recent_memories"] == []
