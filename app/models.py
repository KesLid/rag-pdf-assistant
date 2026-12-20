"""Pydantic v2 models defining the REST API contract and internal records."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class DocumentInfo(BaseModel):
    """Metadata describing an indexed PDF document."""

    id: str
    filename: str
    page_count: int = Field(..., ge=1)
    chunk_count: int = Field(..., ge=1)
    size_bytes: int = Field(..., ge=0)
    is_sample: bool = False
    uploaded_at: str


class ChunkRecord(BaseModel):
    """Single indexed text fragment bound to an exact 1-indexed PDF page."""

    chunk_id: str
    document_id: str
    filename: str
    page_number: int = Field(..., ge=1)
    chunk_index: int = Field(..., ge=0)
    text: str


class Citation(BaseModel):
    """Source citation pointing to an exact document and 1-indexed page number."""

    document_id: str
    filename: str
    page_number: int = Field(..., ge=1)
    chunk_index: int = Field(..., ge=0)
    excerpt: str
    score: float = Field(..., ge=0.0, le=1.0)


class RateLimitInfo(BaseModel):
    """Current per-IP rate limit quota snapshot."""

    limit_per_minute: int = Field(..., ge=1)
    remaining_minute: int = Field(..., ge=0)
    limit_per_day: int = Field(..., ge=1)
    remaining_day: int = Field(..., ge=0)
    reset_seconds: int = Field(..., ge=0)


class AskRequest(BaseModel):
    """Request payload for POST /api/ask."""

    question: str = Field(..., min_length=2, max_length=1000)
    document_ids: Optional[list[str]] = None
    top_k: int = Field(default=4, ge=1, le=8)

    @field_validator("question")
    @classmethod
    def validate_question_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Pytanie musi zawierać co najmniej 2 znaki.")
        return cleaned


class AskResponse(BaseModel):
    """Response payload for POST /api/ask."""

    answer: str
    citations: list[Citation]
    found_in_documents: bool
    mode: str
    model_used: str
    rate_limit: RateLimitInfo
    latency_ms: float = Field(default=0.0, ge=0.0)
    searched_chunks: int = Field(default=0, ge=0)
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    confidence_level: Literal["high", "medium", "low", "none"] = "none"
    suggested_followups: list[str] = Field(default_factory=list)


class SearchRequest(BaseModel):
    """Request payload for POST /api/search."""

    query: str = Field(..., min_length=2, max_length=200)
    document_ids: Optional[list[str]] = None
    limit: int = Field(default=20, ge=1, le=50)

    @field_validator("query")
    @classmethod
    def validate_query_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Szukana fraza musi zawierać co najmniej 2 znaki.")
        return cleaned


class SearchHit(BaseModel):
    """Single page-level phrase search match."""

    document_id: str
    filename: str
    page_number: int = Field(..., ge=1)
    match_count: int = Field(..., ge=1)
    snippet: str


class SearchResponse(BaseModel):
    """Response payload for POST /api/search."""

    query: str
    total_matches: int = Field(..., ge=0)
    latency_ms: float = Field(default=0.0, ge=0.0)
    results: list[SearchHit]


class DocumentCitationStat(BaseModel):
    """Aggregated citation count for a single document."""

    filename: str
    citations_count: int = Field(..., ge=0)


class AnalyticsResponse(BaseModel):
    """Live in-memory RAG session analytics (zero PII / zero API keys)."""

    total_queries: int = Field(..., ge=0)
    grounded_queries: int = Field(..., ge=0)
    ungrounded_queries: int = Field(..., ge=0)
    grounding_rate_pct: float = Field(..., ge=0.0, le=100.0)
    rate_limited_requests: int = Field(..., ge=0)
    search_queries: int = Field(..., ge=0)
    avg_latency_ms: float = Field(..., ge=0.0)
    top_cited_documents: list[DocumentCitationStat] = Field(default_factory=list)
    uptime_seconds: int = Field(..., ge=0)


class PageContentResponse(BaseModel):
    """Response payload for GET /api/documents/{doc_id}/pages/{page_number}."""

    document_id: str
    filename: str
    page_number: int = Field(..., ge=1)
    total_pages: int = Field(..., ge=1)
    text: str


class PageHighlight(BaseModel):
    """Key highlight sentence extracted from a specific 1-indexed PDF page."""

    page_number: int = Field(..., ge=1)
    text: str


class ExtractedFact(BaseModel):
    """Structured fact extracted from a PDF with exact source page."""

    category: Literal["kwota", "procent", "termin", "kontakt", "standard"]
    value: str
    page_number: int = Field(..., ge=1)


class DocumentSummaryResponse(BaseModel):
    """Response payload for GET /api/documents/{doc_id}/summary."""

    document_id: str
    filename: str
    page_count: int = Field(..., ge=1)
    word_count: int = Field(..., ge=0)
    estimated_read_minutes: int = Field(..., ge=1)
    key_highlights: list[PageHighlight] = Field(default_factory=list)
    extracted_facts: list[ExtractedFact] = Field(default_factory=list)
    suggested_questions: list[str] = Field(default_factory=list)


class CompareRequest(BaseModel):
    """Request payload for POST /api/compare."""

    question: str = Field(..., min_length=2, max_length=1000)
    document_ids: Optional[list[str]] = None
    top_k_per_doc: int = Field(default=2, ge=1, le=4)

    @field_validator("question")
    @classmethod
    def validate_compare_question_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Pytanie do porównania musi zawierać co najmniej 2 znaki.")
        return cleaned


class DocumentComparisonItem(BaseModel):
    """Comparison result for a single document in POST /api/compare."""

    document_id: str
    filename: str
    found: bool
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    confidence_level: Literal["high", "medium", "low", "none"] = "none"
    summary: str
    citations: list[Citation] = Field(default_factory=list)


class CompareResponse(BaseModel):
    """Response payload for POST /api/compare."""

    question: str
    latency_ms: float = Field(default=0.0, ge=0.0)
    compared_count: int = Field(..., ge=0)
    matched_documents: int = Field(..., ge=0)
    items: list[DocumentComparisonItem] = Field(default_factory=list)
    rate_limit: RateLimitInfo


class HealthResponse(BaseModel):
    """Response payload for GET /api/health."""

    status: str
    mode: str
    documents_count: int
    version: str


class StatusResponse(BaseModel):
    """Response payload for GET /api/status."""

    mode: str
    model: str
    documents_count: int
    total_pages: int
    total_chunks: int
    rate_limit: RateLimitInfo


class DocumentsListResponse(BaseModel):
    """Response payload for GET /api/documents."""

    documents: list[DocumentInfo]


class UploadResponse(BaseModel):
    """Response payload for POST /api/documents/upload."""

    document: DocumentInfo
    message: str


class LoadSamplesResponse(BaseModel):
    """Response payload for POST /api/documents/load-samples."""

    documents: list[DocumentInfo]
    loaded_count: int


class DeleteDocumentResponse(BaseModel):
    """Response payload for DELETE /api/documents/{doc_id}."""

    deleted: bool
    id: str
