"""Relationship domain vocabulary."""

from enum import Enum


class RelationType(str, Enum):
    RELATED_TO = "RELATED_TO"
    SUPERSEDES = "SUPERSEDES"
    CONTRADICTS = "CONTRADICTS"
    DERIVED_FROM = "DERIVED_FROM"
    UPDATES = "UPDATES"


RELATION_TYPES: tuple[str, ...] = tuple(relation.value for relation in RelationType)
