"""Unit and integration tests for PDF page extraction, chunking, and hybrid RAG retrieval."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.config import PROJECT_ROOT, Settings
from app.llm_client import MultiModeLLMClient
from app.models import ChunkRecord, Citation, DocumentInfo
from app.pdf_processor import (
    chunk_page_text,
    clean_page_text,
    extract_pages,
    is_valid_pdf_magic,
    process_pdf,
)
from app.rag_engine import (
    HybridRAGEngine,
    compute_confidence,
    fold_polish,
    generate_followup_questions,
    search_pages,
    summarize_document,
)
from scripts.generate_sample_pdfs import PageBlock, write_pdf

SAMPLE_DOCS_DIR = PROJECT_ROOT / "sample_docs"
CENNIK_PDF = SAMPLE_DOCS_DIR / "Cennik_Uslug_IT_2026.pdf"
REGULAMIN_PDF = SAMPLE_DOCS_DIR / "Regulamin_i_Procedury_Firmowe.pdf"
RODO_PDF = SAMPLE_DOCS_DIR / "Polityka_Bezpieczenstwa_i_RODO_2026.pdf"


def test_sample_pdfs_exist_and_have_pdf_magic() -> None:
    assert CENNIK_PDF.exists(), "Brak przykładowego pliku Cennik_Uslug_IT_2026.pdf"
    assert REGULAMIN_PDF.exists(), "Brak przykładowego pliku Regulamin_i_Procedury_Firmowe.pdf"
    assert RODO_PDF.exists(), "Brak przykładowego pliku Polityka_Bezpieczenstwa_i_RODO_2026.pdf"

    assert is_valid_pdf_magic(CENNIK_PDF.read_bytes())
    assert is_valid_pdf_magic(REGULAMIN_PDF.read_bytes())
    assert is_valid_pdf_magic(RODO_PDF.read_bytes())
    assert not is_valid_pdf_magic(b"NOT A PDF")
    assert not is_valid_pdf_magic(b"")


def test_extract_pages_preserves_exact_1_indexed_page_numbers() -> None:
    cennik_total, cennik_pages = extract_pages(CENNIK_PDF.read_bytes())
    assert cennik_total == 3
    assert [pnum for pnum, _ in cennik_pages] == [1, 2, 3]
    cennik_flat = [" ".join(text.split()) for _, text in cennik_pages]
    assert "Pakiet Enterprise" in cennik_flat[0]
    assert "14 900 PLN" in cennik_flat[0]
    assert "Migracja" in cennik_flat[1]
    assert "15%" in cennik_flat[2]
    assert "14 dni" in cennik_flat[2]
    assert "VAT" in cennik_flat[2]

    reg_total, reg_pages = extract_pages(REGULAMIN_PDF.read_bytes())
    assert reg_total == 4
    assert [pnum for pnum, _ in reg_pages] == [1, 2, 3, 4]
    reg_flat = [" ".join(text.split()) for _, text in reg_pages]
    assert "3 dni w tygodniu" in reg_flat[0]
    assert "2 godzin" in reg_flat[1]
    assert "zwrot" in reg_flat[2].lower()
    assert "8:00" in reg_flat[3] and "18:00" in reg_flat[3]

    rodo_total, rodo_pages = extract_pages(RODO_PDF.read_bytes())
    assert rodo_total == 3
    assert [pnum for pnum, _ in rodo_pages] == [1, 2, 3]
    rodo_flat = [" ".join(text.split()) for _, text in rodo_pages]
    assert "iod@cloudcraft.pl" in rodo_flat[0]
    assert "5 lat" in rodo_flat[0]
    assert "AES-256" in rodo_flat[1]
    assert "TLS 1.3" in rodo_flat[1]
    assert "6 godzin" in rodo_flat[1]
    assert "72 godzin" in rodo_flat[2]
    assert "14 dni" in rodo_flat[2]


def test_extract_pages_rejects_invalid_and_empty_inputs() -> None:
    with pytest.raises(ValueError):
        extract_pages(b"")

    with pytest.raises(ValueError):
        extract_pages(b"Plain text masquerading as PDF")

    with pytest.raises(ValueError):
        extract_pages(b"%PDF-1.4\ncorrupted-body-without-xref")


def test_chunking_preserves_page_boundaries_and_overlap(tmp_path: Path) -> None:
    pdf_path = tmp_path / "multi_page_test.pdf"
    long_p1 = " ".join(
        f"Akapit numer {i} dotyczący konfiguracji klastra Kubernetes i monitoringu SLA."
        for i in range(1, 22)
    )
    long_p2 = " ".join(
        f"Sekcja druga punkt {i} opisuje politykę backupu oraz szyfrowania danych AES-256."
        for i in range(1, 18)
    )
    write_pdf(
        output_path=pdf_path,
        title="Test Multi-Page",
        author="QA",
        doc_header="QA Multi-Page Header",
        pages=[
            [PageBlock(long_p1, "body")],
            [PageBlock(long_p2, "body")],
            [PageBlock("Strona trzecia: krótka klauzula poufności 2026.", "body")],
        ],
    )

    total_pages, chunks = process_pdf(
        pdf_bytes=pdf_path.read_bytes(),
        document_id="doc-multi",
        filename="multi_page_test.pdf",
        chunk_size=350,
        overlap=80,
    )

    assert total_pages == 3
    page_numbers = {c.page_number for c in chunks}
    assert page_numbers == {1, 2, 3}
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))

    # Every chunk strictly belongs to a single page (never merges page 1 text into page 2).
    p1_chunks = [c for c in chunks if c.page_number == 1]
    p2_chunks = [c for c in chunks if c.page_number == 2]
    p3_chunks = [c for c in chunks if c.page_number == 3]
    assert len(p1_chunks) >= 2
    assert all("AES-256" not in c.text for c in p1_chunks)
    assert all("Kubernetes" not in c.text for c in p2_chunks)
    assert any("poufności" in c.text for c in p3_chunks)


def test_clean_and_chunk_page_text_validation() -> None:
    cleaned = clean_page_text("Linia   1\r\n\r\n\r\nLinia\t2\x00")
    assert cleaned == "Linia 1\n\nLinia 2"

    assert chunk_page_text("   ") == []
    with pytest.raises(ValueError):
        chunk_page_text("Treść testowa", chunk_size=50)


@pytest.fixture(scope="module")
def sample_chunks() -> list[ChunkRecord]:
    _, cennik_chunks = process_pdf(
        CENNIK_PDF.read_bytes(),
        document_id="sample-cennik",
        filename=CENNIK_PDF.name,
    )
    _, regulamin_chunks = process_pdf(
        REGULAMIN_PDF.read_bytes(),
        document_id="sample-regulamin",
        filename=REGULAMIN_PDF.name,
    )
    _, rodo_chunks = process_pdf(
        RODO_PDF.read_bytes(),
        document_id="sample-rodo",
        filename=RODO_PDF.name,
    )
    return cennik_chunks + regulamin_chunks + rodo_chunks


@pytest.mark.parametrize(
    ("query", "expected_doc", "expected_page"),
    [
        (
            "Ile kosztuje pakiet Enterprise i jaki ma czas reakcji SLA?",
            "Cennik_Uslug_IT_2026.pdf",
            1,
        ),
        (
            "Ile kosztuje migracja środowiska średniego do chmury?",
            "Cennik_Uslug_IT_2026.pdf",
            2,
        ),
        (
            "Czy przysługuje rabat przy płatności rocznej?",
            "Cennik_Uslug_IT_2026.pdf",
            3,
        ),
        (
            "Ile dni w tygodniu można pracować zdalnie?",
            "Regulamin_i_Procedury_Firmowe.pdf",
            1,
        ),
        (
            "W jakim czasie należy zgłosić incydent bezpieczeństwa?",
            "Regulamin_i_Procedury_Firmowe.pdf",
            2,
        ),
        (
            "Jaki jest termin wypłaty zwrotu wydatków pracowniczych?",
            "Regulamin_i_Procedury_Firmowe.pdf",
            3,
        ),
        (
            "W jakich godzinach działa wsparcie techniczne?",
            "Regulamin_i_Procedury_Firmowe.pdf",
            4,
        ),
        (
            "Jaki jest adres e-mail Inspektora Ochrony Danych IOD i okres retencji logów?",
            "Polityka_Bezpieczenstwa_i_RODO_2026.pdf",
            1,
        ),
        (
            "Jakie standardy szyfrowania AES-256 i TLS oraz jak często wykonywane są kopie zapasowe?",
            "Polityka_Bezpieczenstwa_i_RODO_2026.pdf",
            2,
        ),
        (
            "W jakim czasie zgłasza się naruszenie RODO do Prezesa UODO i jak często odbywają się testy penetracyjne?",
            "Polityka_Bezpieczenstwa_i_RODO_2026.pdf",
            3,
        ),
    ],
)
def test_rag_retrieval_returns_accurate_page_citations_for_polish_queries(
    sample_chunks: list[ChunkRecord],
    query: str,
    expected_doc: str,
    expected_page: int,
) -> None:
    engine = HybridRAGEngine()
    hits = engine.search(question=query, chunks=sample_chunks, top_k=4)

    assert len(hits) >= 1, f"Expected relevant hits for query: {query}"
    top = hits[0]
    assert top.chunk.filename == expected_doc
    assert top.chunk.page_number == expected_page
    assert 0.0 < top.score <= 1.0

    citation = top.to_citation()
    assert citation.filename == expected_doc
    assert citation.page_number == expected_page
    assert citation.excerpt.strip() != ""


def test_rag_diacritic_insensitive_query_and_document_filter(
    sample_chunks: list[ChunkRecord],
) -> None:
    assert fold_polish("Płatność roczna — Zniżka 15%") == "platnosc roczna — znizka 15%"

    engine = HybridRAGEngine()
    hits = engine.search(
        question="platnosc roczna rabat",
        chunks=sample_chunks,
        document_ids=["sample-cennik"],
        top_k=3,
    )
    assert hits
    assert all(h.chunk.document_id == "sample-cennik" for h in hits)
    assert hits[0].chunk.page_number == 3

    # Asking about remote work while restricted to Cennik should return no hits.
    cross_hits = engine.search(
        question="Ile dni pracy zdalnej przysługuje pracownikowi w modelu hybrydowym?",
        chunks=sample_chunks,
        document_ids=["sample-cennik"],
        top_k=4,
    )
    assert cross_hits == []


def test_out_of_scope_query_returns_found_in_documents_false(
    sample_chunks: list[ChunkRecord],
) -> None:
    engine = HybridRAGEngine()
    hits = engine.search(
        question="Jaki jest przepis na tradycyjną szarlotkę z cynamonem i kruszonką?",
        chunks=sample_chunks,
        top_k=4,
    )
    assert hits == []

    client = MultiModeLLMClient(settings=Settings(llm_provider="demo"))
    result = asyncio.run(
        client.generate_answer(
            question="Jaki jest przepis na tradycyjną szarlotkę z cynamonem i kruszonką?",
            hits=hits,
        )
    )
    assert result.found_in_documents is False
    assert result.mode == "demo"
    assert "Nie znaleziono" in result.answer


def test_demo_mode_answer_includes_inline_page_citations(
    sample_chunks: list[ChunkRecord],
) -> None:
    engine = HybridRAGEngine()
    hits = engine.search(
        question="Ile kosztuje pakiet Enterprise i jaki ma SLA?",
        chunks=sample_chunks,
        top_k=4,
    )
    assert hits

    client = MultiModeLLMClient(settings=Settings(llm_provider="demo"))
    result = asyncio.run(
        client.generate_answer(
            question="Ile kosztuje pakiet Enterprise i jaki ma SLA?",
            hits=hits,
        )
    )
    assert result.found_in_documents is True
    assert result.mode == "demo"
    assert "[Cennik_Uslug_IT_2026.pdf, str. 1]" in result.answer
    assert "14 900" in result.answer or "15 minut" in result.answer


def test_search_pages_polish_diacritic_insensitive_and_snippets() -> None:
    _, cennik_pages = extract_pages(CENNIK_PDF.read_bytes())
    doc = DocumentInfo(
        id="sample-cennik",
        filename=CENNIK_PDF.name,
        page_count=3,
        chunk_count=10,
        size_bytes=CENNIK_PDF.stat().st_size,
        is_sample=True,
        uploaded_at="2026-01-01T00:00:00Z",
    )
    pages_input = [(doc, pnum, txt) for pnum, txt in cennik_pages]

    # Diacritic-insensitive & case-insensitive exact substring search
    total, hits = search_pages("platnosci rocznej", pages_input, limit=10)
    assert total >= 1
    assert len(hits) == 1
    assert hits[0].document_id == "sample-cennik"
    assert hits[0].page_number == 3
    assert hits[0].match_count >= 1
    assert "rocznej" in hits[0].snippet.lower()

    # Limit enforcement & empty result
    total_pln, hits_limited = search_pages("PLN", pages_input, limit=2)
    assert total_pln >= 3
    assert len(hits_limited) == 2
    assert hits_limited[0].match_count >= hits_limited[1].match_count

    total_none, hits_none = search_pages("nieistniejaca fraza xyz123", pages_input)
    assert total_none == 0
    assert hits_none == []


def test_confidence_scoring_and_followup_generation(sample_chunks: list[ChunkRecord]) -> None:
    assert compute_confidence("dowolne pytanie", []) == (0.0, "none")
    assert generate_followup_questions("dowolne pytanie", []) == []

    engine = HybridRAGEngine()
    q = "Ile kosztuje pakiet Enterprise i jaki ma czas reakcji SLA?"
    hits = engine.search(q, sample_chunks, top_k=4)
    citations = [h.to_citation() for h in hits]

    score, level = compute_confidence(q, citations)
    assert 0.0 < score <= 1.0
    assert level in ("high", "medium")

    followups = generate_followup_questions(q, citations)
    assert 1 <= len(followups) <= 3
    assert all(isinstance(f, str) and len(f) > 10 for f in followups)

    # Low-confidence tier calibration
    weak_cit = Citation(
        document_id="doc-x",
        filename="Notatka_Wlasna.pdf",
        page_number=1,
        chunk_index=0,
        excerpt="Krótka wzmianka bez pełnego pokrycia szczegółów.",
        score=0.2,
    )
    weak_score, weak_level = compute_confidence("Bardzo złożone pytanie wielowątkowe o budżet", [weak_cit])
    assert 0.0 <= weak_score < 0.45
    assert weak_level == "low"

    # Follow-ups work for arbitrary non-sample uploaded PDFs too
    custom_followups = generate_followup_questions("Co zawiera ten dokument?", [weak_cit])
    assert 1 <= len(custom_followups) <= 3


def test_summarize_document_extracts_highlights_facts_and_questions() -> None:
    _, cennik_pages = extract_pages(CENNIK_PDF.read_bytes())
    cennik_doc = DocumentInfo(
        id="sample-cennik",
        filename=CENNIK_PDF.name,
        page_count=3,
        chunk_count=10,
        size_bytes=CENNIK_PDF.stat().st_size,
        is_sample=True,
        uploaded_at="2026-01-01T00:00:00Z",
    )
    c_summary = summarize_document(cennik_doc, dict(cennik_pages))
    assert c_summary.document_id == "sample-cennik"
    assert c_summary.page_count == 3
    assert c_summary.word_count > 100
    assert c_summary.estimated_read_minutes >= 1
    assert 1 <= len(c_summary.key_highlights) <= 8
    assert all(1 <= h.page_number <= 3 for h in c_summary.key_highlights)
    assert all("Dokument demonstracyjny" not in h.text for h in c_summary.key_highlights)
    assert 1 <= len(c_summary.extracted_facts) <= 12
    c_categories = {f.category for f in c_summary.extracted_facts}
    assert "kwota" in c_categories
    assert "procent" in c_categories
    assert len(c_summary.suggested_questions) == 3

    _, rodo_pages = extract_pages(RODO_PDF.read_bytes())
    rodo_doc = DocumentInfo(
        id="sample-rodo",
        filename=RODO_PDF.name,
        page_count=3,
        chunk_count=9,
        size_bytes=RODO_PDF.stat().st_size,
        is_sample=True,
        uploaded_at="2026-01-01T00:00:00Z",
    )
    r_summary = summarize_document(rodo_doc, dict(rodo_pages))
    r_categories = {f.category for f in r_summary.extracted_facts}
    assert "kontakt" in r_categories
    assert "standard" in r_categories
    assert "termin" in r_categories
    assert any(
        f.category == "kontakt" and "iod@cloudcraft.pl" in f.value and f.page_number == 1
        for f in r_summary.extracted_facts
    )
    assert len(r_summary.suggested_questions) == 3


