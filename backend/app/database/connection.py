"""MongoDB Atlas connection management.

A single synchronous PyMongo client is created at application startup and
closed on shutdown. Connection problems never crash the process: the health
endpoint reports them, and database routes answer 503 until a connection is
available.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any

from pymongo import MongoClient
from pymongo.database import Database as MongoDatabase
from pymongo.errors import PyMongoError

from app.config import get_settings
from app.database.indexes import ensure_indexes
from app.utils.exceptions import DatabaseUnavailableError

logger = logging.getLogger(__name__)
_URI_CREDENTIALS = re.compile(r"(mongodb(?:\+srv)?://)[^@\s/]+@")


def _safe_error(exc: Exception) -> str:
    """Keep driver diagnostics without ever echoing URI credentials."""
    return _URI_CREDENTIALS.sub(r"\1***@", f"{type(exc).__name__}: {exc}")[:500]


def _ping_client(client: Any) -> None:
    """Ping the server; mongomock has no admin command but exposes server_info."""
    try:
        client.admin.command("ping")
    except NotImplementedError:  # pragma: no cover - in-memory test driver only
        client.server_info()


class Database:
    """Owns the MongoClient and exposes the selected database."""

    def __init__(self) -> None:
        self._client: MongoClient | None = None
        self._database: MongoDatabase | None = None
        self._connected = False
        self._error: str | None = None

    # ------------------------------------------------------------------ lifecycle
    def connect(self) -> bool:
        settings = get_settings()

        if not settings.mongodb_uri:
            self._error = "MONGODB_URI is not configured"
            logger.warning("MongoDB is not configured: %s", self._error)
            return False

        try:
            client: MongoClient = MongoClient(
                settings.mongodb_uri,
                serverSelectionTimeoutMS=settings.mongo_timeout_ms,
                connectTimeoutMS=settings.mongo_timeout_ms,
                maxPoolSize=settings.mongo_max_pool_size,
                minPoolSize=settings.mongo_min_pool_size,
                retryWrites=True,
                tz_aware=True,
                appname="memorymesh-api",
            )
            _ping_client(client)
            database = client[settings.database_name]
            ensure_indexes(database)
        except (PyMongoError, ValueError) as exc:
            self._error = _safe_error(exc)
            logger.error("MongoDB connection failed: %s", self._error)
            self.disconnect()
            return False

        self._client = client
        self._database = database
        self._connected = True
        self._error = None
        logger.info("Connected to MongoDB database '%s'", settings.database_name)
        return True

    def disconnect(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except PyMongoError:  # pragma: no cover - defensive
                logger.exception("Error while closing the MongoDB client")
        self._client = None
        self._database = None
        self._connected = False

    def attach(self, client: Any, database_name: str) -> None:
        """Attach an existing client (used by tests and local tooling)."""
        self._client = client
        self._database = client[database_name]
        self._connected = True
        self._error = None

    # ------------------------------------------------------------------ accessors
    @property
    def database(self) -> MongoDatabase:
        if self._database is None:
            raise DatabaseUnavailableError(
                "The database is not available. Configure MONGODB_URI and try again.",
                details={"reason": self._error or "not connected"},
            )
        return self._database

    @property
    def is_connected(self) -> bool:
        return self._connected and self._database is not None

    @property
    def error(self) -> str | None:
        return self._error

    def ping(self) -> dict[str, Any]:
        """Check connectivity separately from the application health."""
        started = time.perf_counter()
        if self._client is None:
            return {
                "connected": False,
                "database": get_settings().database_name,
                "latency_ms": None,
                "error": self._error or "No MongoDB client configured",
            }
        try:
            _ping_client(self._client)
        except (PyMongoError, NotImplementedError) as exc:
            self._connected = False
            self._error = _safe_error(exc)
            logger.error("MongoDB ping failed: %s", self._error)
            return {
                "connected": False,
                "database": get_settings().database_name,
                "latency_ms": None,
                "error": self._error,
            }

        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "connected": True,
            "database": get_settings().database_name,
            "latency_ms": latency_ms,
            "error": None,
        }


#: Process-wide database manager. Import this object; never create clients in routes.
database = Database()
