"""Application configuration loaded from environment variables."""

import logging
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Runtime settings.

    Values are read from process environment variables and from a local
    ``backend/.env`` file. No credential has a default: if ``MONGODB_URI`` is
    missing the API still starts (so ``/api/health`` can explain the problem)
    and every database route answers 503.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "MemoryMesh API"
    app_version: str = "8.0.0"
    environment: str = "development"
    log_level: str = "INFO"
    log_json: bool | None = None

    mongodb_uri: str = ""
    database_name: str = "memorymesh"
    mongo_timeout_ms: int = 5000
    mongo_max_pool_size: int = 50
    mongo_min_pool_size: int = 1

    frontend_url: str = "http://localhost:5173"
    # Optional extra origins, comma separated (useful for preview deployments).
    frontend_urls: str = ""
    # Preferred production setting: comma-separated exact frontend origins.
    cors_origins: str = ""

    # API docs are useful for a portfolio demo; disable for locked-down deployments.
    docs_enabled: bool = True

    # Defensive limits. Content-Length is checked before route handling and each
    # schema also bounds its own fields.
    max_request_bytes: int = 1_048_576
    rate_limit_enabled: bool = True
    rate_limit_window_seconds: int = 60
    rate_limit_requests: int = 120
    expensive_rate_limit_requests: int = 20
    trust_proxy_headers: bool = False

    max_page_size: int = 100
    default_page_size: int = 20

    # ---------------------------------------------------------- extraction
    # auto: use Ollama when the configured model is reachable, otherwise the
    # deterministic rule extractor. ollama: prefer the local model. rules: skip
    # the model entirely (useful for tests and offline demos).
    extraction_provider: str = "auto"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_timeout_seconds: float = 30.0
    extraction_fallback_enabled: bool = True
    extraction_max_candidates: int = 20

    # ---------------------------------------------------------- reasoning
    # Transparent rule score at or above this value may be applied without a
    # human, but only the explicit resolve/confirm endpoint ever writes.
    reasoning_auto_resolve_threshold: float = 0.85
    # Below this value every proposed decision is marked for manual review.
    reasoning_review_threshold: float = 0.65
    reasoning_max_matches: int = 8

    # ---------------------------------------------------------- embeddings
    # Local Sentence Transformers model. Downloaded once on first use and
    # cached by the library; memory text never leaves this machine.
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_device: str = "cpu"
    embedding_batch_size: int = 32
    embedding_enabled: bool = True

    # ---------------------------------------------------------- retrieval
    retrieval_top_k: int = 5
    retrieval_max_top_k: int = 25
    # MiniLM cosine scores for correct cross-wording matches typically land
    # around 0.30-0.45, so 0.30 is the calibrated default for this model.
    retrieval_min_similarity: float = 0.30
    retrieval_context_limit: int = 6

    # ---------------------------------------------------------- graph
    # Semantic edges are opt-in per request so the stored Phase 5 graph stays
    # authoritative; similarity only ever suggests RELATED_TO.
    graph_semantic_threshold: float = 0.55
    graph_semantic_max_edges: int = 60

    # ---------------------------------------------------------- system
    # Ollama is optional in every environment. A missing model degrades
    # extraction and free-form answers, never memory CRUD or chat proposals.

    # ---------------------------------------------------------- conversations
    # A bounded window of recent turns is sent to the local model; the rest of
    # the history is never included. Long-term memories are always retrieved
    # separately, so chat context and persistent memory stay distinct.
    chat_context_messages: int = 6
    chat_context_max_chars: int = 2400
    chat_max_message_chars: int = 4000
    # Optional: use the local model only to disambiguate an UNKNOWN intent.
    chat_intent_llm_enabled: bool = True
    # Semantic identification must be decisive before a chat message can
    # propose deleting a memory.
    # Calibrated for all-MiniLM-L6-v2: a correct, uniquely matching memory
    # typically scores ~0.40 here. The margin check below is the primary guard
    # against deleting the wrong record.
    chat_delete_min_similarity: float = 0.35
    chat_related_top_k: int = 5

    @property
    def extraction_provider_name(self) -> str:
        value = self.extraction_provider.strip().lower()
        return value if value in {"auto", "ollama", "rules"} else "auto"

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() in {"production", "prod"}

    @property
    def allowed_origins(self) -> list[str]:
        """Exact configured origins plus loopback aliases in development.

        Production never gets a wildcard: only the explicit list is returned.
        ``CORS_ORIGINS`` is the preferred setting; the older ``FRONTEND_URL``
        variables remain supported for backwards compatibility.
        """
        configured = [
            self.frontend_url,
            *self.frontend_urls.split(","),
            *self.cors_origins.split(","),
        ]
        origins = [
            origin.strip().rstrip("/")
            for origin in configured
            if origin.strip() and origin.strip() != "*"
        ]

        if not self.is_production:
            origins.extend(["http://localhost:5173", "http://127.0.0.1:5173"])

        return list(dict.fromkeys(origins))

    @property
    def json_logs(self) -> bool:
        return self.is_production if self.log_json is None else self.log_json

    def validate_runtime(self) -> list[str]:
        """Validate configuration and return human-readable warnings.

        Development may start without a database so the health endpoint can
        explain the problem. Production fails fast on missing required values.
        """
        errors: list[str] = []
        if not self.mongodb_uri.strip():
            errors.append("MONGODB_URI is required.")
        if self.is_production:
            if not self.allowed_origins:
                errors.append(
                    "CORS_ORIGINS (or FRONTEND_URL) must list the deployed frontend origin."
                )
            if "*" in {origin.strip() for origin in self.cors_origins.split(",")}:
                errors.append("Wildcard CORS origins are not allowed in production.")
        if self.max_request_bytes < 1024:
            errors.append("MAX_REQUEST_BYTES must be at least 1024.")
        if self.rate_limit_requests < 1 or self.expensive_rate_limit_requests < 1:
            errors.append("Rate limit values must be positive integers.")

        if errors and self.is_production:
            raise RuntimeError("Invalid production configuration: " + " ".join(errors))
        for error in errors:
            logger.warning("Configuration warning: %s", error)
        return errors


@lru_cache
def get_settings() -> Settings:
    return Settings()
