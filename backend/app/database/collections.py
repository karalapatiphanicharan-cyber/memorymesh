"""Collection names and typed accessors."""

from pymongo.collection import Collection
from pymongo.database import Database as MongoDatabase

MEMORIES = "memories"
MEMORY_HISTORY = "memory_history"
MEMORY_RELATIONS = "memory_relations"
MEMORY_CONFLICTS = "memory_conflicts"
MEMORY_EVENTS = "memory_events"
MEMORY_SOURCES = "memory_sources"
MEMORY_CANDIDATES = "memory_candidates"
MEMORY_EMBEDDINGS = "memory_embeddings"
CONVERSATIONS = "conversations"
CONVERSATION_MESSAGES = "conversation_messages"
MEMORY_PROPOSALS = "memory_proposals"

COLLECTIONS: tuple[str, ...] = (
    MEMORIES,
    MEMORY_HISTORY,
    MEMORY_RELATIONS,
    MEMORY_CONFLICTS,
    MEMORY_EVENTS,
    MEMORY_SOURCES,
    MEMORY_CANDIDATES,
    MEMORY_EMBEDDINGS,
    CONVERSATIONS,
    CONVERSATION_MESSAGES,
    MEMORY_PROPOSALS,
)


def get_collection(database: MongoDatabase, name: str) -> Collection:
    """Return a collection handle. Names are internal constants only."""
    if name not in COLLECTIONS:
        raise ValueError(f"Unknown collection: {name}")
    return database[name]


def ensure_collections(database: MongoDatabase) -> None:
    """Create every collection up front so Atlas shows the full schema."""
    existing = set(database.list_collection_names())
    for name in COLLECTIONS:
        if name not in existing:
            database.create_collection(name)
