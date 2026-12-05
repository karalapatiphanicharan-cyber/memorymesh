"""Deterministic, dependency-free embedding test doubles.

No test downloads the real Sentence Transformer model.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

TOPICS: tuple[tuple[str, ...], ...] = (
    ("education", "university", "degree", "study", "studying", "engineering", "college"),
    ("work", "job", "employer", "company", "role", "office"),
    ("project", "building", "built", "app", "application"),
    ("location", "city", "live", "living", "berlin", "home"),
)


class FakeEmbeddingModel:
    model_name = "fake-mini"
    dimension = 5

    def __init__(self) -> None:
        self.loaded = False
        self.calls = 0

    def load(self) -> "FakeEmbeddingModel":
        self.loaded = True
        return self

    def encode(self, texts, batch_size: int = 32):
        self.calls += 1
        vectors = []
        for text in texts:
            lowered = str(text).casefold()
            vector = np.array(
                [
                    float(sum(1 for word in words if word in lowered))
                    for words in TOPICS
                ]
                + [0.2],
                dtype=np.float32,
            )
            norm = float(np.linalg.norm(vector))
            vectors.append(vector / norm)
        return np.vstack(vectors) if vectors else np.zeros((0, self.dimension), dtype=np.float32)

    def status(self):
        return {
            "model_name": self.model_name,
            "device": "cpu",
            "loaded": self.loaded,
            "dimension": self.dimension,
            "error": None,
        }


class FailingEmbeddingModel(FakeEmbeddingModel):
    def encode(self, texts, batch_size: int = 32):
        from app.embeddings.model import EmbeddingModelUnavailable

        raise EmbeddingModelUnavailable("embedding model is unavailable in this test")


class StubOllamaClient:
    def __init__(self, *, ready: bool = False, response: str = "", error: Exception | None = None):
        self.ready = ready
        self.response = response
        self.error = error
        self.prompts: list[str] = []

    def status(self):
        return SimpleNamespace(reachable=self.ready, model_installed=self.ready)

    def complete(self, prompt: str, num_predict: int = 300) -> str:
        self.prompts.append(prompt)
        if self.error is not None:
            raise self.error
        return self.response


def make_memory(
    memory_id: str,
    *,
    value: str,
    attribute: str = "University",
    category: str = "Education",
    subject: str = "User",
    context: str = "",
    status: str = "current",
    valid_from=None,
    valid_to=None,
    confidence: float = 0.9,
) -> dict:
    return {
        "memory_id": memory_id,
        "subject": subject,
        "attribute": attribute,
        "value": value,
        "category": category,
        "context": context,
        "confidence": confidence,
        "source": "Manual entry",
        "source_id": None,
        "valid_from": valid_from,
        "valid_to": valid_to,
        "created_at": valid_from,
        "updated_at": valid_from,
        "status": status,
    }
