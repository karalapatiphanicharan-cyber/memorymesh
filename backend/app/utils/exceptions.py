"""Application error hierarchy mapped to consistent JSON responses."""

from typing import Any


class AppError(Exception):
    """Base class for errors that are safe to expose to API clients."""

    status_code: int = 400
    code: str = "BAD_REQUEST"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details


class ValidationAppError(AppError):
    status_code = 400
    code = "VALIDATION_ERROR"


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"


class DuplicateResourceError(AppError):
    status_code = 409
    code = "DUPLICATE_RESOURCE"


class InvalidStateError(AppError):
    status_code = 409
    code = "INVALID_STATE"


class DatabaseUnavailableError(AppError):
    status_code = 503
    code = "DATABASE_UNAVAILABLE"


class ExtractionUnavailableError(AppError):
    """The configured extraction provider cannot run and fallback is disabled."""

    status_code = 503
    code = "EXTRACTION_UNAVAILABLE"


class EmbeddingUnavailableError(AppError):
    """The local embedding model could not be loaded or executed."""

    status_code = 503
    code = "EMBEDDING_UNAVAILABLE"


class EmbeddingDimensionError(AppError):
    """Stored embeddings and the query do not share a dimension."""

    status_code = 409
    code = "EMBEDDING_DIMENSION_MISMATCH"
