"""Unit and integration tests for PDF page extraction, chunking, and hybrid RAG retrieval."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.config import PROJECT_ROOT, Settings
from app.llm_client import MultiModeLLMClient
from app.models import ChunkRecord
from app.pdf_processor import (
    chunk_page_text,
    clean_page_text,
    extract_pages,
    is_valid_pdf_magic,
    process_pdf,
)
from app.rag_engine import HybridRAGEngine, fold_polish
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
