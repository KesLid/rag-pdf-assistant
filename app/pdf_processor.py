"""Page-by-page PDF text extraction and overlap chunking with exact page tracking."""

from __future__ import annotations

import io
import re
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.models import ChunkRecord

PDF_MAGIC_HEADER = b"%PDF-"
DEFAULT_CHUNK_SIZE = 650
DEFAULT_CHUNK_OVERLAP = 120

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HORIZONTAL_SPACE_RE = re.compile(r"[ \t\u00a0]+")
_EXCESS_NEWLINES_RE = re.compile(r"\n{3,}")


def is_valid_pdf_magic(pdf_bytes: bytes) -> bool:
    """Return True if raw bytes begin with the PDF magic header (%PDF-)."""
    return bool(pdf_bytes) and pdf_bytes.startswith(PDF_MAGIC_HEADER)


def clean_page_text(raw_text: str) -> str:
    """Normalize whitespace while preserving line structure for tables and price lists."""
    if not raw_text:
        return ""

    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS_RE.sub("", text)

    cleaned_lines: list[str] = []
    for line in text.split("\n"):
        collapsed = _HORIZONTAL_SPACE_RE.sub(" ", line).strip()
        cleaned_lines.append(collapsed)

    joined = "\n".join(cleaned_lines)
    joined = _EXCESS_NEWLINES_RE.sub("\n\n", joined)
    return joined.strip()


def chunk_page_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """Split text of a single PDF page into overlapping chunks without crossing pages."""
    cleaned = clean_page_text(text)
    if not cleaned:
        return []

    if chunk_size < 100:
        raise ValueError("chunk_size must be at least 100 characters.")
    effective_overlap = max(0, min(overlap, chunk_size // 2))

    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    total_len = len(cleaned)

    while start < total_len:
        end = min(start + chunk_size, total_len)

        if end < total_len:
            window = cleaned[start:end]
            split_pos = -1

            # Prefer natural semantic boundaries in the second half of the chunk.
            min_break = max(1, int(len(window) * 0.45))
            for separator in ("\n\n", "\n", ". ", "? ", "! ", "; ", " "):
                candidate = window.rfind(separator)
                if candidate >= min_break:
                    split_pos = candidate + len(separator)
                    break

            if split_pos > 0:
                end = start + split_pos

        fragment = cleaned[start:end].strip()
        if fragment:
            chunks.append(fragment)

        if end >= total_len:
            break

        next_start = max(end - effective_overlap, start + 1)
        # Snap overlap start forward to a clean word boundary when feasible.
        if next_start > start and next_start < end:
            space_idx = cleaned.find(" ", next_start, end)
            if space_idx != -1 and space_idx - next_start <= 30:
                next_start = space_idx + 1

        start = next_start

    return chunks


def extract_pages(pdf_bytes: bytes) -> tuple[int, list[tuple[int, str]]]:
    """Parse a PDF page-by-page returning (total_page_count, [(1_indexed_page, text), ...])."""
    if not pdf_bytes:
        raise ValueError("Plik PDF jest pusty.")
    if not is_valid_pdf_magic(pdf_bytes):
        raise ValueError("Nieprawidłowy plik PDF: brak nagłówka binarnego %PDF-.")

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes), strict=False)
    except (PdfReadError, Exception) as exc:
        raise ValueError(f"Nie udało się odczytać pliku PDF: {exc}") from exc

    if reader.is_encrypted:
        try:
            decrypt_result = reader.decrypt("")
        except Exception as exc:
            raise ValueError("Plik PDF jest zaszyfrowany hasłem i nie może zostać przetworzony.") from exc
        if not decrypt_result:
            raise ValueError("Plik PDF jest zabezpieczony hasłem i nie może zostać odczytany.")

    total_pages = len(reader.pages)
    if total_pages == 0:
        raise ValueError("Plik PDF nie zawiera żadnych stron.")

    pages: list[tuple[int, str]] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            raw_text = page.extract_text() or ""
        except Exception as exc:
            raise ValueError(f"Błąd podczas odczytu tekstu ze strony {idx}: {exc}") from exc

        cleaned = clean_page_text(raw_text)
        if cleaned:
            pages.append((idx, cleaned))

    if not pages:
        raise ValueError(
            "Nie udało się wyodrębnić tekstu z pliku PDF (dokument może być pusty lub składać się wyłącznie ze skanów obrazów)."
        )

    return total_pages, pages


def process_pdf_with_pages(
    pdf_bytes: bytes,
    document_id: str,
    filename: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> tuple[int, dict[int, str], list[ChunkRecord]]:
    """Extract text page-by-page returning (total_pages, page_text_map, chunks)."""
    total_pages, pages = extract_pages(pdf_bytes)

    page_texts: dict[int, str] = {}
    chunks: list[ChunkRecord] = []
    chunk_index = 0
    for page_number, page_text in pages:
        page_texts[page_number] = page_text
        page_chunks = chunk_page_text(page_text, chunk_size=chunk_size, overlap=overlap)
        for text_fragment in page_chunks:
            chunks.append(
                ChunkRecord(
                    chunk_id=f"{document_id}-c{chunk_index}",
                    document_id=document_id,
                    filename=filename,
                    page_number=page_number,
                    chunk_index=chunk_index,
                    text=text_fragment,
                )
            )
            chunk_index += 1

    if not chunks:
        raise ValueError("Nie udało się utworzyć fragmentów tekstowych z dokumentu PDF.")

    return total_pages, page_texts, chunks


def process_pdf(
    pdf_bytes: bytes,
    document_id: str,
    filename: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> tuple[int, list[ChunkRecord]]:
    """Extract text page-by-page and build ChunkRecord list preserving exact 1-indexed pages."""
    total_pages, _page_texts, chunks = process_pdf_with_pages(
        pdf_bytes=pdf_bytes,
        document_id=document_id,
        filename=filename,
        chunk_size=chunk_size,
        overlap=overlap,
    )
    return total_pages, chunks
