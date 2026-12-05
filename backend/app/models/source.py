"""Source provenance vocabulary."""

from enum import Enum


class SourceType(str, Enum):
    CONVERSATION = "Conversation"
    MANUAL_ENTRY = "Manual entry"
    DOCUMENT_IMPORT = "Document import"
    CONFLICT_REVIEW = "Conflict review"


SOURCE_TYPES: tuple[str, ...] = tuple(source.value for source in SourceType)
