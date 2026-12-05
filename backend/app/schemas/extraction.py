"""Extraction request/response schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.candidate import ExtractionMethod
from app.schemas.candidate import CandidateResponse

ProviderName = Literal["auto", "ollama", "rules"]
SourceType = Literal["user_input", "conversation", "document"]


class ExtractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    text: str = Field(min_length=1, max_length=4000, examples=["I know Python and Java."])
    source_type: SourceType = "user_input"
    # Optional per-request override; the default comes from EXTRACTION_PROVIDER.
    provider: ProviderName | None = None


class ExtractionResponse(BaseModel):
    success: bool = True
    extraction_method: ExtractionMethod
    provider: ProviderName
    model: str | None = None
    fallback_used: bool = False
    candidate_count: int = Field(ge=0)
    candidates: list[CandidateResponse] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    insufficient: bool = False
    message: str | None = None


class ExtractionStatusResponse(BaseModel):
    provider: ProviderName
    active_provider: ExtractionMethod
    model: str
    ollama_available: bool
    model_available: bool
    fallback_available: bool
    timeout_seconds: float
    models: list[str] = Field(default_factory=list)
    message: str
