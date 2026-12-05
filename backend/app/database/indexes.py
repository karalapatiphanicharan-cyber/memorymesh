"""Index definitions for the MemoryMesh collections.

Only indexes that support real query patterns are created:

* unique public identifiers and dedupe constraints;
* status/category/source filtering on memories;
* chronological listing of memories, events, history and conflicts;
* relationship lookups by either endpoint.
"""

import logging

from pymongo.database import Database as MongoDatabase
from pymongo.errors import PyMongoError

from app.database.collections import ensure_collections

logger = logging.getLogger(__name__)

IndexSpec = tuple[str, list[tuple[str, int]], dict]

INDEXES: list[IndexSpec] = [
    # memories
    ("memories", [("memory_id", 1)], {"unique": True, "name": "ux_memories_memory_id"}),
    ("memories", [("category", 1)], {"name": "ix_memories_category"}),
    ("memories", [("status", 1)], {"name": "ix_memories_status"}),
    (
        "memories",
        [("status", 1), ("category", 1)],
        {"name": "ix_memories_status_category"},
    ),
    (
        "memories",
        [("status", 1), ("updated_at", -1)],
        {"name": "ix_memories_status_updated"},
    ),
    ("memories", [("subject", 1)], {"name": "ix_memories_subject"}),
    ("memories", [("source", 1)], {"name": "ix_memories_source"}),
    ("memories", [("created_at", -1)], {"name": "ix_memories_created_at"}),
    ("memories", [("updated_at", -1)], {"name": "ix_memories_updated_at"}),
    # history
    ("memory_history", [("history_id", 1)], {"unique": True, "name": "ux_history_history_id"}),
    ("memory_history", [("memory_id", 1), ("changed_at", 1)], {"name": "ix_history_memory"}),
    # relations
    ("memory_relations", [("relation_id", 1)], {"unique": True, "name": "ux_relations_relation_id"}),
    (
        "memory_relations",
        [("source_memory_id", 1), ("target_memory_id", 1), ("relation_type", 1)],
        {"unique": True, "name": "ux_relations_pair_type"},
    ),
    ("memory_relations", [("target_memory_id", 1)], {"name": "ix_relations_target"}),
    # conflicts
    ("memory_conflicts", [("conflict_id", 1)], {"unique": True, "name": "ux_conflicts_conflict_id"}),
    ("memory_conflicts", [("status", 1), ("created_at", -1)], {"name": "ix_conflicts_status"}),
    ("memory_conflicts", [("old_memory_id", 1)], {"name": "ix_conflicts_old_memory"}),
    ("memory_conflicts", [("new_memory_id", 1)], {"name": "ix_conflicts_new_memory"}),
    # events
    ("memory_events", [("event_id", 1)], {"unique": True, "name": "ux_events_event_id"}),
    ("memory_events", [("memory_id", 1), ("timestamp", 1)], {"name": "ix_events_memory"}),
    ("memory_events", [("event_type", 1)], {"name": "ix_events_type"}),
    (
        "memory_events",
        [("event_type", 1), ("timestamp", -1)],
        {"name": "ix_events_type_timestamp"},
    ),
    ("memory_events", [("timestamp", -1)], {"name": "ix_events_timestamp"}),
    # sources
    ("memory_sources", [("source_id", 1)], {"unique": True, "name": "ux_sources_source_id"}),
    ("memory_sources", [("source_type", 1)], {"name": "ix_sources_type"}),
    # extraction candidates
    (
        "memory_candidates",
        [("candidate_id", 1)],
        {"unique": True, "name": "ux_candidates_candidate_id"},
    ),
    (
        "memory_candidates",
        [("status", 1), ("created_at", -1)],
        {"name": "ix_candidates_status"},
    ),
    ("memory_candidates", [("category", 1)], {"name": "ix_candidates_category"}),
    ("memory_candidates", [("memory_id", 1)], {"name": "ix_candidates_memory"}),
    (
        "memory_candidates",
        [("review_status", 1), ("created_at", -1)],
        {"name": "ix_candidates_review_status"},
    ),
    (
        "memory_candidates",
        [("resolution_status", 1)],
        {"name": "ix_candidates_resolution_status"},
    ),
    ("memory_candidates", [("decision_type", 1)], {"name": "ix_candidates_decision"}),
    # embeddings (one record per memory; lookups by model for re-indexing)
    (
        "memory_embeddings",
        [("memory_id", 1)],
        {"unique": True, "name": "ux_embeddings_memory_id"},
    ),
    (
        "memory_embeddings",
        [("model_name", 1), ("embedding_dimension", 1)],
        {"name": "ix_embeddings_model"},
    ),
    (
        "memory_embeddings",
        [("updated_at", -1)],
        {"name": "ix_embeddings_updated_at"},
    ),
    # Phase 7 conversations
    (
        "conversations",
        [("conversation_id", 1)],
        {"unique": True, "name": "ux_conversations_conversation_id"},
    ),
    (
        "conversations",
        [("updated_at", -1)],
        {"name": "ix_conversations_updated_at"},
    ),
    (
        "conversations",
        [("last_message_at", -1)],
        {"name": "ix_conversations_last_message_at"},
    ),
    (
        "conversations",
        [("status", 1)],
        {"name": "ix_conversations_status"},
    ),
    (
        "conversations",
        [("status", 1), ("last_message_at", -1)],
        {"name": "ix_conversations_status_last_message"},
    ),
    # Phase 7 messages (chronological replay per conversation)
    (
        "conversation_messages",
        [("message_id", 1)],
        {"unique": True, "name": "ux_messages_message_id"},
    ),
    (
        "conversation_messages",
        [("conversation_id", 1), ("sequence", 1)],
        {"name": "ix_messages_conversation_sequence"},
    ),
    (
        "conversation_messages",
        [("conversation_id", 1), ("client_message_id", 1)],
        {"name": "ix_messages_client_id"},
    ),
    # Phase 7 memory proposals
    (
        "memory_proposals",
        [("proposal_id", 1)],
        {"unique": True, "name": "ux_proposals_proposal_id"},
    ),
    (
        "memory_proposals",
        [("conversation_id", 1), ("created_at", 1)],
        {"name": "ix_proposals_conversation"},
    ),
    (
        "memory_proposals",
        [("candidate_id", 1)],
        {"name": "ix_proposals_candidate"},
    ),
    (
        "memory_proposals",
        [("status", 1)],
        {"name": "ix_proposals_status"},
    ),
    (
        "memory_proposals",
        [("status", 1), ("created_at", -1)],
        {"name": "ix_proposals_status_created"},
    ),
]


def ensure_indexes(database: MongoDatabase) -> int:
    """Create collections and indexes idempotently. Returns the index count."""
    ensure_collections(database)
    created = 0
    for collection_name, keys, options in INDEXES:
        try:
            database[collection_name].create_index(keys, **options)
        except PyMongoError:  # pragma: no cover - Atlas permission edge cases
            logger.exception(
                "Could not create index '%s' on %s", options.get("name"), collection_name
            )
        else:
            created += 1
    return created
