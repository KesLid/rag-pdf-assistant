"""FastAPI application entrypoint for the RAG PDF Assistant."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import time
from typing import Optional

from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.analytics import SessionAnalytics
from app.config import PROJECT_ROOT, Settings, get_settings
from app.llm_client import LLMClientError, MultiModeLLMClient
from app.models import (
    AnalyticsResponse,
    AskRequest,
    AskResponse,
    CompareRequest,
    CompareResponse,
    DeleteDocumentResponse,
    DocumentComparisonItem,
    DocumentsListResponse,
    DocumentSummaryResponse,
    HealthResponse,
    LoadSamplesResponse,
    PageContentResponse,
    SearchRequest,
    SearchResponse,
    StatusResponse,
    UploadResponse,
)
from app.pdf_processor import is_valid_pdf_magic
from app.rag_engine import (
    HybridRAGEngine,
    compute_confidence,
    generate_followup_questions,
    search_pages,
    summarize_document,
)
from app.rate_limiter import SlidingWindowRateLimiter, extract_client_ip
from app.storage import DocumentStorage


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    """Build and wire the FastAPI application with configurable settings."""
    cfg = settings or get_settings()
    static_dir = PROJECT_ROOT / "static"
    static_dir.mkdir(parents=True, exist_ok=True)

    storage = DocumentStorage(
        data_dir=cfg.data_path,
        sample_docs_dir=cfg.sample_docs_path,
    )
    rate_limiter = SlidingWindowRateLimiter(
        limit_per_minute=cfg.rate_limit_per_minute,
        limit_per_day=cfg.rate_limit_per_day,
    )
    rag_engine = HybridRAGEngine()
    llm_client = MultiModeLLMClient(settings=cfg)
    analytics = SessionAnalytics()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        storage.load_from_disk()
        if cfg.auto_load_samples and storage.count_documents() == 0:
            storage.load_sample_documents()
        yield

    app = FastAPI(
        title="Asystent AI do przeszukiwania dokumentacji i plików PDF (RAG)",
        version=cfg.app_version,
        lifespan=lifespan,
    )

    app.state.settings = cfg
    app.state.storage = storage
    app.state.rate_limiter = rate_limiter
    app.state.rag_engine = rag_engine
    app.state.llm_client = llm_client
    app.state.analytics = analytics

    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_index():
        index_file = static_dir / "index.html"
        if not index_file.exists():
            raise HTTPException(
                status_code=404,
                detail="Brak pliku static/index.html.",
            )
        return FileResponse(str(index_file))

    @app.get("/api/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            mode=cfg.effective_provider,
            documents_count=storage.count_documents(),
            version=cfg.app_version,
        )

    @app.get("/api/status", response_model=StatusResponse)
    async def status(request: Request) -> StatusResponse:
        client_ip = extract_client_ip(request)
        docs_count, total_pages, total_chunks = storage.get_stats()
        return StatusResponse(
            mode=cfg.effective_provider,
            model=cfg.effective_model,
            documents_count=docs_count,
            total_pages=total_pages,
            total_chunks=total_chunks,
            rate_limit=rate_limiter.peek(client_ip),
        )

    @app.get("/api/documents", response_model=DocumentsListResponse)
    async def list_documents() -> DocumentsListResponse:
        return DocumentsListResponse(documents=storage.list_documents())

    @app.post(
        "/api/documents/upload",
        response_model=UploadResponse,
        status_code=201,
    )
    async def upload_document(
        request: Request,
        file: UploadFile = File(...),
    ):
        client_ip = extract_client_ip(request)
        allowed, rate_info, retry_after = rate_limiter.check_and_consume(client_ip)
        if not allowed:
            analytics.record_rate_limit()
            return JSONResponse(
                status_code=429,
                content={
                    "detail": (
                        f"Przekroczono limit zapytań ({cfg.rate_limit_per_minute}/min "
                        f"lub {cfg.rate_limit_per_day}/dzień). Spróbuj ponownie za {retry_after} s."
                    ),
                    "retry_after_seconds": retry_after,
                    "rate_limit": rate_info.model_dump(),
                },
                headers=rate_limiter.headers_for(rate_info, retry_after=retry_after),
            )

        raw_name = (file.filename or "").strip()
        safe_filename = Path(raw_name).name
        if not safe_filename or not safe_filename.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400,
                detail="Dozwolone są wyłącznie pliki z rozszerzeniem .pdf.",
            )

        max_bytes = cfg.max_upload_bytes
        content = await file.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Plik przekracza maksymalny dozwolony rozmiar ({cfg.max_upload_mb} MB).",
            )

        if not content:
            raise HTTPException(
                status_code=400,
                detail="Przesłany plik PDF jest pusty.",
            )

        if not is_valid_pdf_magic(content):
            raise HTTPException(
                status_code=400,
                detail="Plik nie jest poprawnym dokumentem PDF (brak sygnatury %PDF-).",
            )

        try:
            doc_info = storage.index_pdf_bytes(
                pdf_bytes=content,
                filename=safe_filename,
                is_sample=False,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        payload = UploadResponse(
            document=doc_info,
            message=(
                f"Zaindeksowano dokument „{doc_info.filename}” "
                f"({doc_info.page_count} str., {doc_info.chunk_count} fragmentów)."
            ),
        )
        return JSONResponse(
            status_code=201,
            content=payload.model_dump(),
            headers=rate_limiter.headers_for(rate_info),
        )

    @app.post("/api/documents/load-samples", response_model=LoadSamplesResponse)
    async def load_samples() -> LoadSamplesResponse:
        documents, loaded_count = storage.load_sample_documents()
        return LoadSamplesResponse(documents=documents, loaded_count=loaded_count)

    @app.get(
        "/api/documents/{doc_id}/pages/{page_number}",
        response_model=PageContentResponse,
    )
    async def get_document_page(doc_id: str, page_number: int) -> PageContentResponse:
        doc = storage.get_document(doc_id)
        if doc is None:
            raise HTTPException(
                status_code=404,
                detail=f"Nie znaleziono dokumentu o identyfikatorze '{doc_id}'.",
            )
        result = storage.get_page_content(doc_id, page_number)
        if result is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    f"Strona {page_number} jest poza zakresem dokumentu "
                    f"„{doc.filename}” (liczba stron: {doc.page_count})."
                ),
            )
        doc_info, page_text = result
        return PageContentResponse(
            document_id=doc_info.id,
            filename=doc_info.filename,
            page_number=page_number,
            total_pages=doc_info.page_count,
            text=page_text,
        )

    @app.get(
        "/api/documents/{doc_id}/summary",
        response_model=DocumentSummaryResponse,
    )
    async def get_document_summary(doc_id: str) -> DocumentSummaryResponse:
        result = storage.get_document_pages_map(doc_id)
        if result is None:
            raise HTTPException(
                status_code=404,
                detail=f"Nie znaleziono dokumentu o identyfikatorze '{doc_id}'.",
            )
        doc_info, pages_map = result
        return summarize_document(doc_info, pages_map)

    @app.delete("/api/documents/{doc_id}", response_model=DeleteDocumentResponse)
    async def delete_document(doc_id: str) -> DeleteDocumentResponse:
        deleted = storage.delete_document(doc_id)
        if not deleted:
            raise HTTPException(
                status_code=404,
                detail=f"Nie znaleziono dokumentu o identyfikatorze '{doc_id}'.",
            )
        return DeleteDocumentResponse(deleted=True, id=doc_id)

    @app.post("/api/ask", response_model=AskResponse)
    async def ask_question(
        request: Request,
        payload: AskRequest,
        x_llm_provider: Optional[str] = Header(default=None, alias="X-LLM-Provider"),
        x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    ):
        client_ip = extract_client_ip(request)
        allowed, rate_info, retry_after = rate_limiter.check_and_consume(client_ip)
        if not allowed:
            analytics.record_rate_limit()
            return JSONResponse(
                status_code=429,
                content={
                    "detail": (
                        f"Przekroczono limit zapytań ({cfg.rate_limit_per_minute}/min "
                        f"lub {cfg.rate_limit_per_day}/dzień). Spróbuj ponownie za {retry_after} s."
                    ),
                    "retry_after_seconds": retry_after,
                    "rate_limit": rate_info.model_dump(),
                },
                headers=rate_limiter.headers_for(rate_info, retry_after=retry_after),
            )

        started_at = time.perf_counter()
        chunks = storage.get_chunks(payload.document_ids)
        searched_chunks = len(chunks)
        hits = rag_engine.search(
            question=payload.question,
            chunks=chunks,
            document_ids=payload.document_ids,
            top_k=payload.top_k,
        )

        try:
            gen_result = await llm_client.generate_answer(
                question=payload.question,
                hits=hits,
                override_provider=x_llm_provider,
                override_api_key=x_api_key,
            )
        except LLMClientError as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.message},
                headers=rate_limiter.headers_for(rate_info),
            )

        latency_ms = round((time.perf_counter() - started_at) * 1000.0, 1)
        citations = [hit.to_citation() for hit in hits] if gen_result.found_in_documents else []
        confidence_score, confidence_level = compute_confidence(payload.question, citations)
        suggested_followups = generate_followup_questions(payload.question, citations)

        analytics.record_ask(
            found=gen_result.found_in_documents,
            latency_ms=latency_ms,
            citation_filenames=[c.filename for c in citations],
        )

        response_model = AskResponse(
            answer=gen_result.answer,
            citations=citations,
            found_in_documents=gen_result.found_in_documents,
            mode=gen_result.mode,
            model_used=gen_result.model_used,
            rate_limit=rate_info,
            latency_ms=latency_ms,
            searched_chunks=searched_chunks,
            confidence_score=confidence_score,
            confidence_level=confidence_level,
            suggested_followups=suggested_followups,
        )
        return JSONResponse(
            status_code=200,
            content=response_model.model_dump(),
            headers=rate_limiter.headers_for(rate_info),
        )

    @app.post("/api/search", response_model=SearchResponse)
    async def search_documents(payload: SearchRequest) -> SearchResponse:
        started_at = time.perf_counter()
        pages = storage.get_pages(payload.document_ids)
        total_matches, hits = search_pages(payload.query, pages, limit=payload.limit)
        latency_ms = round((time.perf_counter() - started_at) * 1000.0, 1)
        analytics.record_search()
        return SearchResponse(
            query=payload.query,
            total_matches=total_matches,
            latency_ms=latency_ms,
            results=hits,
        )

    @app.post("/api/compare", response_model=CompareResponse)
    async def compare_documents(
        request: Request,
        payload: CompareRequest,
    ):
        client_ip = extract_client_ip(request)
        allowed, rate_info, retry_after = rate_limiter.check_and_consume(client_ip)
        if not allowed:
            analytics.record_rate_limit()
            return JSONResponse(
                status_code=429,
                content={
                    "detail": (
                        f"Przekroczono limit zapytań ({cfg.rate_limit_per_minute}/min "
                        f"lub {cfg.rate_limit_per_day}/dzień). Spróbuj ponownie za {retry_after} s."
                    ),
                    "retry_after_seconds": retry_after,
                    "rate_limit": rate_info.model_dump(),
                },
                headers=rate_limiter.headers_for(rate_info, retry_after=retry_after),
            )

        started_at = time.perf_counter()
        if payload.document_ids is None:
            target_docs = storage.list_documents()[:6]
        else:
            target_docs = []
            for doc_id in dict.fromkeys(payload.document_ids):
                doc = storage.get_document(doc_id)
                if doc is not None:
                    target_docs.append(doc)
                if len(target_docs) >= 6:
                    break

        items: list[DocumentComparisonItem] = []
        all_cited_filenames: list[str] = []

        for doc in target_docs:
            doc_chunks = storage.get_chunks([doc.id])
            hits = rag_engine.search(
                question=payload.question,
                chunks=doc_chunks,
                document_ids=[doc.id],
                top_k=payload.top_k_per_doc,
            )
            citations = [hit.to_citation() for hit in hits]
            conf_score, conf_level = compute_confidence(payload.question, citations)
            if hits:
                summary = llm_client.synthesize_comparison_summary(
                    payload.question,
                    hits,
                    max_points=2,
                )
                all_cited_filenames.extend(c.filename for c in citations)
            else:
                summary = "Brak wzmianki w tym dokumencie."

            items.append(
                DocumentComparisonItem(
                    document_id=doc.id,
                    filename=doc.filename,
                    found=bool(hits),
                    confidence_score=conf_score,
                    confidence_level=conf_level,
                    summary=summary,
                    citations=citations,
                )
            )

        items.sort(
            key=lambda item: (not item.found, -item.confidence_score, item.filename.lower())
        )
        matched_documents = sum(1 for item in items if item.found)
        latency_ms = round((time.perf_counter() - started_at) * 1000.0, 1)

        analytics.record_ask(
            found=matched_documents > 0,
            latency_ms=latency_ms,
            citation_filenames=all_cited_filenames,
        )

        response_model = CompareResponse(
            question=payload.question,
            latency_ms=latency_ms,
            compared_count=len(items),
            matched_documents=matched_documents,
            items=items,
            rate_limit=rate_info,
        )
        return JSONResponse(
            status_code=200,
            content=response_model.model_dump(),
            headers=rate_limiter.headers_for(rate_info),
        )

    @app.get("/api/analytics", response_model=AnalyticsResponse)
    async def get_analytics() -> AnalyticsResponse:
        return analytics.snapshot()

    return app


app = create_app()
