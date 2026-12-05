"""Service-level tests: memory lifecycle without HTTP."""

from app.models.memory import MemoryStatus
from app.schemas.memory import MemoryCreate, MemoryUpdate
from app.services.event_service import EventService
from app.services.history_service import HistoryService
from app.services.memory_service import MemoryService
from app.services.relation_service import RelationService
from app.utils.pagination import Pagination


def _service(database) -> MemoryService:
    events = EventService(database)
    history = HistoryService(database)
    return MemoryService(database, events, history)


def test_create_update_archive_cycle(mongo_db):
    service = _service(mongo_db)
    created = service.create(
        MemoryCreate(
            subject="User",
            attribute="Favorite language",
            value="Python",
            category="Skills",
            confidence=0.9,
            source="Manual entry",
        )
    )

    assert created["status"] == MemoryStatus.CURRENT.value
    assert service.stats()["total"] == 1

    previous, updated = service.update(
        created["memory_id"], MemoryUpdate(value="Rust", confidence=0.95)
    )
    assert previous["value"] == "Python"
    assert updated["value"] == "Rust"
    assert updated["status"] == "current"

    history = mongo_db["memory_history"].count_documents(
        {"memory_id": created["memory_id"]}
    )
    assert history == 2

    archived = service.archive(created["memory_id"])
    assert archived["status"] == MemoryStatus.ARCHIVED.value
    assert archived["valid_to"] is not None
    assert service.archive(created["memory_id"])["status"] == "archived"
    assert mongo_db["memory_history"].count_documents(
        {"memory_id": created["memory_id"]}
    ) == 3
    assert mongo_db["memory_events"].count_documents(
        {"memory_id": created["memory_id"], "event_type": "ARCHIVED"}
    ) == 1


def test_relations_survive_archive(mongo_db):
    service = _service(mongo_db)
    first = service.create(
        MemoryCreate(
            subject="User",
            attribute="City",
            value="Berlin",
            category="Personal",
            confidence=0.9,
        )
    )
    second = service.create(
        MemoryCreate(
            subject="User",
            attribute="Country",
            value="Germany",
            category="Personal",
            confidence=0.9,
        )
    )

    relations = RelationService(mongo_db)
    relation = relations.ensure(first["memory_id"], second["memory_id"], "RELATED_TO")
    assert relation["relation_id"].startswith("rel_")

    service.archive(first["memory_id"])

    assert mongo_db["memory_relations"].count_documents(
        {"relation_id": relation["relation_id"]}
    ) == 1


def test_list_search_and_sort(mongo_db):
    service = _service(mongo_db)
    service.create(
        MemoryCreate(
            subject="User",
            attribute="Interest",
            value="Bouldering",
            category="Personal",
            confidence=0.8,
        )
    )
    service.create(
        MemoryCreate(
            subject="User",
            attribute="Interest",
            value="Chess",
            category="Personal",
            confidence=0.7,
        )
    )

    pagination = Pagination(page=1, limit=10)
    items, total = service.list(pagination, search="chess")
    assert total == 1
    assert items[0]["value"] == "Chess"

    items, total = service.list(pagination, sort_by="confidence", sort_order="asc")
    assert total == 2
    assert items[0]["value"] == "Chess"
