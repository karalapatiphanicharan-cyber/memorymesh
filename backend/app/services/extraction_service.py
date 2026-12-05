"""Application service around the extraction engine.

``extract`` and ``preview`` are stateless; ``process`` persists the validated
candidates. Persistence is a separate step so a preview can never write to the
candidate queue by accident.
"""

from __future__ import annotations

from app.extraction.extractor import ExtractionEngine
from app.services.candidate_service import CandidateService


class ExtractionService:
    def __init__(self, engine: ExtractionEngine | None = None) -> None:
        self.engine = engine or ExtractionEngine()

    def extract(
        self,
        text: str,
        source_type: str = "user_input",
        provider: str | None = None,
    ) -> dict:
        result = self.engine.extract(text, source_type, provider)
        return self._response(result)

    def process(
        self,
        text: str,
        source_type: str,
        candidates: CandidateService,
        provider: str | None = None,
    ) -> dict:
        result = self.engine.extract(text, source_type, provider)
        stored = candidates.persist_many(result.candidates)
        return self._response(result, candidates=stored)

    @staticmethod
    def _response(result, candidates: list[dict] | None = None) -> dict:
        items = result.candidates if candidates is None else candidates
        return {
            "success": True,
            "extraction_method": result.extraction_method.value,
            "provider": result.provider,
            "model": result.model,
            "fallback_used": result.fallback_used,
            "candidate_count": len(items),
            "candidates": items,
            "warnings": result.warnings,
            "insufficient": result.insufficient or not items,
            "message": result.message,
        }
