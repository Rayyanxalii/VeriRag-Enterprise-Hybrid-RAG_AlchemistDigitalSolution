"""Shapes of the JSON the API accepts and returns. The frontend mirrors them in src/api/types.ts."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from app.config import Settings
from app.models import AnswerResult, RetrievedChunk


class ConfigOut(BaseModel):
    departments: list[str]
    file_types: list[str]
    max_upload_mb: int
    admin_password_required: bool


class DocumentOut(BaseModel):
    id: UUID
    name: str
    file_type: str
    department: str
    size_bytes: int
    status: Literal["processing", "ready", "failed"]
    error_message: str | None
    page_count: int | None
    chunk_count: int
    flagged_passages: int
    uploaded_at: datetime


class ChatIn(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]
    document_id: UUID | None = None
    department: str | None = None


class ClaimOut(BaseModel):
    text: str
    chunk_ids: list[int]


class EvidenceOut(BaseModel):
    chunk_id: int
    document_id: str
    document_name: str
    department: str
    citation_label: str
    section_heading: str
    page_number: int | None
    content: str
    bm25_rank: int | None
    dense_rank: int | None
    similarity: float | None
    rrf_score: float
    relevance: float

    @classmethod
    def from_chunk(cls, chunk: RetrievedChunk) -> "EvidenceOut":
        return cls(**{name: getattr(chunk, name) for name in cls.model_fields})


class ChatOut(BaseModel):
    status: Literal["answered", "abstained", "blocked"]
    message: str
    reason: str
    claims: list[ClaimOut]
    not_covered: str
    removed_claims: int
    evidence: list[EvidenceOut]
    min_relevance: float
    min_similarity: float
    retrieval_ms: int
    rerank_ms: int
    generation_ms: int
    total_ms: int
    prompt_tokens: int
    completion_tokens: int

    @classmethod
    def from_result(cls, result: AnswerResult, settings: Settings) -> "ChatOut":
        return cls(
            status=result.status,
            message=result.message,
            reason=result.reason,
            claims=[ClaimOut(text=claim.text, chunk_ids=claim.chunk_ids) for claim in result.claims],
            not_covered=result.not_covered,
            removed_claims=result.removed_claims,
            evidence=[EvidenceOut.from_chunk(chunk) for chunk in result.evidence],
            min_relevance=settings.min_relevance,
            min_similarity=settings.min_similarity,
            retrieval_ms=result.retrieval_ms,
            rerank_ms=result.rerank_ms,
            generation_ms=result.generation_ms,
            total_ms=result.total_ms,
            prompt_tokens=result.usage.prompt_tokens,
            completion_tokens=result.usage.completion_tokens,
        )


class QueryLogOut(BaseModel):
    id: int
    created_at: datetime
    question: str
    document_id: UUID | None
    department: str | None
    status: str
    reason: str
    answer: str
    citations: list[str]
    top_relevance: float
    retrieval_ms: int
    rerank_ms: int
    generation_ms: int
    total_ms: int
    prompt_tokens: int
    completion_tokens: int


class UsageSummaryOut(BaseModel):
    total_queries: int
    answered: int
    abstained: int
    blocked: int
    errors: int
    prompt_tokens: int
    completion_tokens: int
    avg_retrieval_ms: int
    avg_answer_ms: int


class ActivityOut(BaseModel):
    summary: UsageSummaryOut
    logs: list[QueryLogOut]
