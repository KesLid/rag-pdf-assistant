"""Pydantic v2 models defining the REST API contract and internal records."""

from __future__ import annotations

from typing import Optional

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


class PageContentResponse(BaseModel):
    """Response payload for GET /api/documents/{doc_id}/pages/{page_number}."""

    document_id: str
    filename: str
    page_number: int = Field(..., ge=1)
    total_pages: int = Field(..., ge=1)
    text: str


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
