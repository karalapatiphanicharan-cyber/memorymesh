"""Document serialization helpers.

Responses are JSON-safe: Mongo internals are stripped, datetimes are kept as
aware UTC values so Pydantic renders ISO-8601 strings, and nested documents are
cleaned recursively.
"""

from datetime import UTC, datetime
from typing import Any, Mapping

from bson import ObjectId


def serialize_value(value: Any) -> Any:
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        moment = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        return moment.isoformat().replace("+00:00", "Z")
    if isinstance(value, Mapping):
        return {key: serialize_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialize_value(item) for item in value]
    return value


def serialize_document(document: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Remove ``_id`` and return a JSON-compatible copy of a document."""
    if document is None:
        return None
    cleaned = {key: value for key, value in document.items() if key != "_id"}
    return serialize_value(cleaned)


def strip_object_id(document: Mapping[str, Any]) -> dict[str, Any]:
    """Remove ``_id`` but keep datetimes for Pydantic response models."""
    return {key: value for key, value in document.items() if key != "_id"}
