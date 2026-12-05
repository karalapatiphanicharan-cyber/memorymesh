"""Sentence Transformer loading and batch encoding.

The model is loaded lazily, once per process, and cached. No request reloads it.
Embedding runs on CPU by default; the configured device is passed straight to
Sentence Transformers. Loading failures raise :class:`EmbeddingModelUnavailable`
so callers can degrade gracefully instead of crashing the application.
"""

from __future__ import annotations

import logging
import threading
from functools import lru_cache
from typing import Any, Sequence

import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingModelUnavailable(RuntimeError):
    """The local embedding model could not be imported, loaded or run."""


class EmbeddingModel:
    """Thin, thread-safe wrapper around ``SentenceTransformer``."""

    def __init__(self, model_name: str, device: str = "cpu") -> None:
        self.model_name = model_name
        self.device = device
        self._model: Any | None = None
        self._dimension: int | None = None
        self._error: str | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ loading
    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def dimension(self) -> int | None:
        return self._dimension

    @property
    def error(self) -> str | None:
        return self._error

    def load(self) -> Any:
        """Load the model once. Concurrent callers wait for the same load."""
        if self._model is not None:
            return self._model

        with self._lock:
            if self._model is not None:
                return self._model
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:  # pragma: no cover - environment issue
                self._error = (
                    "sentence-transformers is not installed. Run "
                    "`pip install -r backend/requirements.txt`."
                )
                raise EmbeddingModelUnavailable(self._error) from exc

            try:
                logger.info(
                    "Loading embedding model '%s' on %s (first use downloads it)",
                    self.model_name,
                    self.device,
                )
                model = SentenceTransformer(self.model_name, device=self.device)
                getter = getattr(model, "get_embedding_dimension", None) or getattr(
                    model, "get_sentence_embedding_dimension"
                )
                dimension = getter()
                if not dimension:
                    raise EmbeddingModelUnavailable(
                        "The embedding model did not report an embedding dimension."
                    )
                self._model = model
                self._dimension = int(dimension)
                self._error = None
                logger.info(
                    "Embedding model ready: %s (%s dimensions)",
                    self.model_name,
                    self._dimension,
                )
                return model
            except EmbeddingModelUnavailable:
                raise
            except Exception as exc:  # model download, disk, torch, ...
                self._error = (
                    f"Could not load '{self.model_name}': {type(exc).__name__}: {exc}"
                )
                logger.error("%s", self._error)
                raise EmbeddingModelUnavailable(self._error) from exc

    # ----------------------------------------------------------------- encoding
    def encode(self, texts: Sequence[str], batch_size: int = 32) -> np.ndarray:
        """Return L2-normalised float32 embeddings, shape ``(n, dimension)``."""
        cleaned = [text if isinstance(text, str) else str(text) for text in texts]
        if not cleaned:
            dimension = self._dimension or 0
            return np.zeros((0, dimension), dtype=np.float32)

        model = self.load()
        try:
            vectors = model.encode(
                cleaned,
                batch_size=max(1, int(batch_size)),
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        except Exception as exc:  # pragma: no cover - runtime/model failure
            self._error = f"Embedding failed: {type(exc).__name__}: {exc}"
            logger.error("%s", self._error)
            raise EmbeddingModelUnavailable(self._error) from exc

        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.ndim == 1:
            matrix = matrix.reshape(1, -1)
        if matrix.ndim != 2 or matrix.shape[0] != len(cleaned):
            raise EmbeddingModelUnavailable(
                "The embedding model returned an unexpected shape."
            )
        if matrix.shape[1] == 0:
            raise EmbeddingModelUnavailable("The embedding model returned empty vectors.")
        if self._dimension is None:
            self._dimension = int(matrix.shape[1])
        elif matrix.shape[1] != self._dimension:
            raise EmbeddingModelUnavailable(
                f"Embedding dimension changed: expected {self._dimension}, "
                f"got {matrix.shape[1]}."
            )
        return matrix

    def status(self) -> dict[str, Any]:
        return {
            "model_name": self.model_name,
            "device": self.device,
            "loaded": self.is_loaded,
            "dimension": self._dimension,
            "error": self._error,
        }


@lru_cache(maxsize=2)
def get_embedding_model(model_name: str, device: str = "cpu") -> EmbeddingModel:
    """Process-wide model wrapper. Cached by configuration, never per request."""
    return EmbeddingModel(model_name, device)
