"""Seed the demo workspace with the approved Phase 2 dataset.

Usage (from ``backend/``):

    python -m app.database.seed          # only when the database is empty
    python -m app.database.seed --force  # replace the six project collections

Never runs automatically at application startup, so production data cannot be
overwritten by a deploy.
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pymongo import MongoClient
from pymongo.database import Database as MongoDatabase

from app.config import get_settings
from app.database.collections import COLLECTIONS
from app.database.indexes import ensure_indexes
from app.utils.object_id import new_id

logger = logging.getLogger(__name__)

SEED_FILE = Path(__file__).with_name("seed_data.json")


def _parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def load_seed_data() -> dict[str, list[dict[str, Any]]]:
    with SEED_FILE.open(encoding="utf-8") as handle:
        return json.load(handle)


def seed_database(database: MongoDatabase, *, force: bool = False) -> dict[str, int]:
    """Insert the demo dataset. Returns per-collection inserted counts."""
    data = load_seed_data()

    if database["memories"].estimated_document_count() > 0 and not force:
        logger.info("Database already contains memories; seed skipped (use --force).")
        return {}

    if force:
        for name in COLLECTIONS:
            database[name].delete_many({})

    ensure_indexes(database)

    memories = []
    sources = []
    for record in data["memories"]:
        memory = {
            **record,
            "valid_from": _parse_timestamp(record.get("valid_from")),
            "valid_to": _parse_timestamp(record.get("valid_to")),
            "created_at": _parse_timestamp(record["created_at"]),
            "updated_at": _parse_timestamp(record["updated_at"]),
        }
        source_id = new_id("src")
        memory["source_id"] = source_id
        memories.append(memory)
        sources.append(
            {
                "source_id": source_id,
                "source_type": record["source"],
                "source_reference": record["memory_id"],
                "description": record.get("context") or "Imported from the Phase 2 demo dataset",
                "created_at": memory["created_at"],
            }
        )

    relations = [
        {
            **record,
            "created_at": _parse_timestamp(record.get("created_at"))
            or datetime.now(UTC),
        }
        for record in data["relations"]
    ]

    conflicts = [
        {
            "conflict_id": record["conflict_id"],
            "old_memory_id": record["old_memory_id"],
            "new_memory_id": record["new_memory_id"],
            "conflict_type": record["conflict_type"],
            "explanation": record["explanation"],
            "suggested_action": record.get("suggested_action"),
            "status": record["status"],
            "confidence": record.get("confidence", 0.5),
            "resolution": record.get("resolution"),
            "reviewed_by": record.get("reviewed_by"),
            "note": None,
            "created_at": _parse_timestamp(record["detected_at"]),
            "resolved_at": _parse_timestamp(record.get("resolved_at")),
        }
        for record in data["conflicts"]
    ]

    events = [
        {
            **record,
            "timestamp": _parse_timestamp(record["timestamp"]),
        }
        for record in data["events"]
    ]

    if memories:
        database["memories"].insert_many(memories)
    if sources:
        database["memory_sources"].insert_many(sources)
    if relations:
        database["memory_relations"].insert_many(relations)
    if conflicts:
        database["memory_conflicts"].insert_many(conflicts)
    if events:
        database["memory_events"].insert_many(events)

    counts = {
        "memories": len(memories),
        "memory_sources": len(sources),
        "memory_relations": len(relations),
        "memory_conflicts": len(conflicts),
        "memory_events": len(events),
        "memory_history": 0,
    }
    logger.info("Seeded %s", counts)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed MemoryMesh with demo data")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Delete existing documents in the six project collections first.",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = get_settings()
    if not settings.mongodb_uri:
        raise SystemExit(
            "MONGODB_URI is not set. Copy backend/.env.example to backend/.env first."
        )

    client: MongoClient = MongoClient(
        settings.mongodb_uri, serverSelectionTimeoutMS=settings.mongo_timeout_ms
    )
    try:
        client.admin.command("ping")
        counts = seed_database(client[settings.database_name], force=args.force)
        if counts:
            print(f"Seeded {settings.database_name}: {counts}")
        else:
            print("Nothing inserted; the database is not empty.")
    finally:
        client.close()


if __name__ == "__main__":
    main()
