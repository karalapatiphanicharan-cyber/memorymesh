"""Embedding text, generation, idempotence, dimensions and failures."""

from __future__ import annotations

import numpy as np
import pytest

from app.embeddings.embedding_service import EmbeddingService
from app.embeddings.model import EmbeddingModelUnavailable
from app.embeddings.similarity import cosine_similarity, is_valid_vector, normalize
from app.embeddings.text_builder import TEXT_VERSION, build_memory_text, content_hash
from app.services.embedding_sync_service import EmbeddingSyncService
from app.services.event_service import EventService
from app.services.history_service import HistoryService
from app.services.memory_service import MemoryService
from app.schemas.memory import MemoryCreate, MemoryUpdate
from tests.fakes import FailingEmbeddingModel, FakeEmbeddingModel, make_memory


def memory():
    return make_memory(
        "mem_test",
        value="Gitam University",
        attribute="University",
        category="Education",
        context="Undergraduate education",
    )


def test_text_builder_uses_existing_fields_only():
    text = build_memory_text(memory())
    assert text == (
        "Subject: User. Category: Education. Attribute: University. "
        "Value: Gitam University. Context: Undergraduate education."
    )
    assert content_hash(text) == content_hash(text)
    assert content_hash(text) != content_hash(text + " ")
    assert TEXT_VERSION


def test_embedding_generation_stores_metadata_and_dimension(mongo_db):
    model = FakeEmbeddingModel()
    service = EmbeddingService(mongo_db, model=model)
    result = service.generate_for_memory(memory())

    assert result["status"] == "created"
    record = result["record"]
    assert record["embedding_dimension"] == 5
    assert record["model_name"] == "fake-mini"
    assert record["content_hash"] == content_hash(build_memory_text(memory()))
    assert len(record["embedding"]) == 5
    assert mongo_db["memory_embeddings"].count_documents({}) == 1


def test_embeddings_are_normalised_and_batch_encoded(mongo_db):
    model = FakeEmbeddingModel()
    service = EmbeddingService(mongo_db, model=model)
    matrix = service.embed_texts(["studying at university", "working at a company"])

    assert matrix.shape == (2, 5)
    assert np.allclose(np.linalg.norm(matrix, axis=1), 1.0, atol=1e-5)
    assert model.calls == 1


def test_unchanged_content_does_not_regenerate(mongo_db):
    model = FakeEmbeddingModel()
    service = EmbeddingService(mongo_db, model=model)
    service.generate_for_memory(memory())
    second = service.generate_for_memory(memory())

    assert second["status"] == "unchanged"
    assert model.calls == 1

    changed = {**memory(), "value": "Stanford University"}
    third = service.generate_for_memory(changed)
    assert third["status"] == "updated"
    assert model.calls == 2

    forced = service.generate_for_memory(changed, force=True)
    assert forced["status"] == "updated"
    assert model.calls == 3


def test_dimension_is_read_from_the_model_not_assumed(mongo_db):
    model = FakeEmbeddingModel()
    service = EmbeddingService(mongo_db, model=model)
    mongo_db["memories"].insert_one(memory())
    service.generate_for_memory(memory())
    status = service.status()

    assert status["embedding_dimension"] == model.dimension
    assert status["memories_embedded"] == 1
    assert status["memories_missing"] == 0


def test_model_failure_raises_and_writes_no_record(mongo_db):
    service = EmbeddingService(mongo_db, model=FailingEmbeddingModel())
    with pytest.raises(EmbeddingModelUnavailable):
        service.generate_for_memory(memory())
    assert mongo_db["memory_embeddings"].count_documents({}) == 0


def test_backfill_creates_missing_embeddings_and_reports_failures(mongo_db):
    mongo_db["memories"].insert_one(memory())
    service = EmbeddingService(mongo_db, model=FakeEmbeddingModel())
    summary = service.backfill(limit=10)

    assert summary["processed"] == 1
    assert summary["created"] == 1
    assert summary["failed"] == 0
    assert summary["embedding_dimension"] == 5


def test_status_detects_stale_and_missing_records(mongo_db):
    mongo_db["memories"].insert_one(memory())
    mongo_db["memories"].insert_one(
        make_memory("mem_other", value="Another fact", attribute="Note")
    )
    service = EmbeddingService(mongo_db, model=FakeEmbeddingModel())
    service.generate_for_memory(memory())

    status = service.status()
    assert status["memories_total"] == 2
    assert status["memories_embedded"] == 1
    assert status["memories_missing"] == 1


class RecordingSync:
    def __init__(self):
        self.memories = []

    def sync_memory(self, memory, force=False):
        self.memories.append(memory["memory_id"])
        return {"status": "created", "record": {}}


def test_memory_create_and_update_trigger_embedding_sync(mongo_db):
    sync = RecordingSync()
    service = MemoryService(mongo_db, EventService(mongo_db), HistoryService(mongo_db), embeddings=sync)
    created = service.create(
        MemoryCreate(
            subject="User",
            attribute="University",
            value="Gitam University",
            category="Education",
        )
    )
    assert sync.memories == [created["memory_id"]]

    service.update(created["memory_id"], MemoryUpdate(value="Stanford University"))
    assert sync.memories == [created["memory_id"], created["memory_id"]]

    service.update(created["memory_id"], MemoryUpdate(confidence=0.5))
    assert len(sync.memories) == 2  # confidence does not change embedded text


def test_similarity_handles_valid_invalid_and_mismatched_vectors():
    identical = cosine_similarity(np.array([1, 0, 0, 0], dtype=np.float32), np.array([[1, 0, 0, 0]], dtype=np.float32))
    similar = cosine_similarity(np.array([1, 1, 0, 0], dtype=np.float32), np.array([[1, 0.9, 0, 0]], dtype=np.float32))
    unrelated = cosine_similarity(np.array([1, 0, 0, 0], dtype=np.float32), np.array([[0, 1, 0, 0]], dtype=np.float32))

    assert identical[0] == pytest.approx(1.0)
    assert similar[0] > 0.99
    assert unrelated[0] == pytest.approx(0.0)

    zero = cosine_similarity(np.array([0, 0, 0, 0], dtype=np.float32), np.array([[1, 0, 0, 0]], dtype=np.float32))
    assert zero[0] == pytest.approx(0.0)
    assert not is_valid_vector(np.array([0, 0, 0, 0], dtype=np.float32))

    with pytest.raises(ValueError):
        cosine_similarity(np.array([1, 0], dtype=np.float32), np.array([[1, 0, 0]], dtype=np.float32))

    assert np.allclose(np.linalg.norm(normalize(np.array([3.0, 4.0]))), 1.0)
