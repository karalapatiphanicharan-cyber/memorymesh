"""Dashboard analytics computed from live MongoDB data."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database as MongoDatabase

from app.database.collections import (
    MEMORIES,
    MEMORY_CONFLICTS,
    MEMORY_EVENTS,
)
from app.models.memory import MEMORY_CATEGORIES, MEMORY_STATUSES
from app.utils.serializers import strip_object_id

ACTIVITY_EVENT_TYPES = ("CREATED", "UPDATED", "REPLACED")


class AnalyticsService:
    def __init__(self, database: MongoDatabase) -> None:
        self.memories = database[MEMORIES]
        self.conflicts = database[MEMORY_CONFLICTS]
        self.events = database[MEMORY_EVENTS]

    # ------------------------------------------------------------------ helpers
    def _status_counts(self) -> dict[str, int]:
        result: dict[str, int] = {}
        for status in MEMORY_STATUSES:
            result[status] = self.memories.count_documents({"status": status})
        return result

    def _seven_day_activity(self, today: datetime) -> tuple[list[dict], int, int]:
        end = datetime.combine(today.date(), time.max, tzinfo=UTC)
        days = [today.date() - timedelta(days=offset) for offset in range(6, -1, -1)]
        start = datetime.combine(days[0], time.min, tzinfo=UTC)

        documents = self.events.find(
            {
                "timestamp": {"$gte": start, "$lte": end},
                "event_type": {"$in": list(ACTIVITY_EVENT_TYPES)},
            },
            {"event_type": 1, "timestamp": 1},
        )
        buckets = {day.isoformat(): {"created": 0, "updated": 0} for day in days}
        for document in documents:
            stamp = document["timestamp"]
            key = (stamp.date() if isinstance(stamp, datetime) else today.date()).isoformat()
            bucket = buckets.get(key)
            if bucket is None:
                continue
            if document["event_type"] == "CREATED":
                bucket["created"] += 1
            else:
                bucket["updated"] += 1

        activity = [{"date": day.isoformat(), **buckets[day.isoformat()]} for day in days]
        return activity, sum(item["created"] for item in activity), sum(
            item["updated"] for item in activity
        )

    def _previous_week_created(self, today: datetime) -> int:
        end = datetime.combine(today.date(), time.min, tzinfo=UTC)
        start = end - timedelta(days=7)
        return self.events.count_documents(
            {"timestamp": {"$gte": start, "$lt": end}, "event_type": "CREATED"}
        )

    @staticmethod
    def _trend(current: int, previous: int) -> float:
        if previous == 0:
            return 100.0 if current > 0 else 0.0
        return round(((current - previous) / previous) * 100, 1)

    # ------------------------------------------------------------------ query
    def dashboard(self) -> dict[str, Any]:
        today = datetime.now(UTC)
        status_counts = self._status_counts()
        total = self.memories.count_documents({})

        category_distribution = [
            {"category": category, "count": self.memories.count_documents({"category": category})}
            for category in MEMORY_CATEGORIES
        ]
        status_distribution = [
            {"status": status, "count": status_counts[status]} for status in MEMORY_STATUSES
        ]

        activity, created_last_week, updated_last_week = self._seven_day_activity(today)
        previous_week = self._previous_week_created(today)

        recent_activity = []
        recent_events = list(
            self.events.find({}).sort("timestamp", DESCENDING).limit(5)
        )
        memory_ids = [event["memory_id"] for event in recent_events]
        memory_map = {
            document["memory_id"]: document
            for document in self.memories.find({"memory_id": {"$in": memory_ids}})
        }
        for event in recent_events:
            memory = memory_map.get(event["memory_id"], {})
            subject = memory.get("subject", "Memory")
            attribute = memory.get("attribute", "")
            summary = f"{subject} · {attribute}".strip(" ·")
            if event.get("new_value"):
                summary = f"{summary}: {event['new_value']}"
            recent_activity.append(
                {
                    "event_id": event["event_id"],
                    "memory_id": event["memory_id"],
                    "event_type": event["event_type"],
                    "summary": summary,
                    "timestamp": event["timestamp"],
                }
            )

        recent_memories = [
            strip_object_id(document)
            for document in self.memories.find({}).sort("updated_at", DESCENDING).limit(5)
        ]

        total_conflicts = self.conflicts.count_documents({})
        pending_conflicts = self.conflicts.count_documents({"status": "pending"})
        resolved_conflicts = self.conflicts.count_documents({"status": "resolved"})

        return {
            "total_memories": total,
            "current_memories": status_counts["current"],
            "historical_memories": status_counts["historical"],
            "disputed_memories": status_counts["disputed"],
            "archived_memories": status_counts["archived"],
            "total_conflicts": total_conflicts,
            "pending_conflicts": pending_conflicts,
            "resolved_conflicts": resolved_conflicts,
            "category_distribution": category_distribution,
            "status_distribution": status_distribution,
            "seven_day_activity": activity,
            "recent_activity": recent_activity,
            "recent_memories": recent_memories,
            "trends": {
                "total": self._trend(created_last_week, previous_week),
                "current": self._trend(created_last_week, previous_week),
                "historical": self._trend(updated_last_week, previous_week),
                "conflicts": self._trend(pending_conflicts, total_conflicts - pending_conflicts),
            },
        }
