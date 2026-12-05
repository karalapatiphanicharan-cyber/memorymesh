"""Local sentence-embedding support for semantic memory retrieval."""

from app.embeddings.embedding_service import EmbeddingService
from app.embeddings.model import (
    EmbeddingModel,
    EmbeddingModelUnavailable,
    get_embedding_model,
)
from app.embeddings.text_builder import (
    build_candidate_text,
    build_memory_text,
    content_hash,
)

__all__ = [
    "EmbeddingModel",
    "EmbeddingModelUnavailable",
    "EmbeddingService",
    "build_candidate_text",
    "build_memory_text",
    "content_hash",
    "get_embedding_model",
]
