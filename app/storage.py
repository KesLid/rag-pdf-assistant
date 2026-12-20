"""In-memory + JSON-persisted document and chunk store."""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.models import ChunkRecord, DocumentInfo
from app.pdf_processor import process_pdf_with_pages

logger = logging.getLogger(__name__)

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _sample_doc_id(filename: str) -> str:
    stem = Path(filename).stem.lower()
    slug = _SLUG_RE.sub("-", stem).strip("-") or "sample"
    return f"sample-{slug[:40]}"


class DocumentStorage:
    """Thread-safe store for indexed PDF metadata and page-tagged chunks."""

    def __init__(self, data_dir: Path, sample_docs_dir: Path) -> None:
        self.data_dir = data_dir
        self.sample_docs_dir = sample_docs_dir
        self.index_path = self.data_dir / "index.json"
        self._lock = threading.RLock()
        self._documents: dict[str, DocumentInfo] = {}
        self._chunks_by_doc: dict[str, list[ChunkRecord]] = {}
        self._pages_by_doc: dict[str, dict[int, str]] = {}

    def _persist(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "documents": [doc.model_dump() for doc in self._documents.values()],
            "chunks": [
                chunk.model_dump()
                for doc_chunks in self._chunks_by_doc.values()
                for chunk in doc_chunks
            ],
            "pages": {
                doc_id: {str(page_num): text for page_num, text in pages.items()}
                for doc_id, pages in self._pages_by_doc.items()
            },
        }
        tmp_path = self.data_dir / f".index.{uuid.uuid4().hex[:8]}.tmp"
        tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_path, self.index_path)

    @staticmethod
    def _reconstruct_pages_from_chunks(chunks: list[ChunkRecord]) -> dict[int, str]:
        """Fallback page reconstruction for older index.json files without a 'pages' map."""
        grouped: dict[int, list[str]] = {}
        for chunk in chunks:
            grouped.setdefault(chunk.page_number, []).append(chunk.text)
        return {page_num: "\n\n".join(parts) for page_num, parts in grouped.items()}

    def load_from_disk(self) -> None:
        """Restore persisted documents, pages, and chunks if index.json exists."""
        with self._lock:
            if not self.index_path.exists():
                return
            try:
                raw = json.loads(self.index_path.read_text(encoding="utf-8"))
                docs: dict[str, DocumentInfo] = {}
                for doc_data in raw.get("documents", []):
                    doc = DocumentInfo.model_validate(doc_data)
                    docs[doc.id] = doc

                chunks_by_doc: dict[str, list[ChunkRecord]] = {doc_id: [] for doc_id in docs}
                for chunk_data in raw.get("chunks", []):
                    chunk = ChunkRecord.model_validate(chunk_data)
                    if chunk.document_id in chunks_by_doc:
                        chunks_by_doc[chunk.document_id].append(chunk)

                raw_pages = raw.get("pages")
                pages_by_doc: dict[str, dict[int, str]] = {}
                for doc_id in docs:
                    if isinstance(raw_pages, dict) and isinstance(raw_pages.get(doc_id), dict):
                        pages_by_doc[doc_id] = {
                            int(page_num): str(text)
                            for page_num, text in raw_pages[doc_id].items()
                        }
                    else:
                        pages_by_doc[doc_id] = self._reconstruct_pages_from_chunks(
                            chunks_by_doc[doc_id]
                        )

                self._documents = docs
                self._chunks_by_doc = chunks_by_doc
                self._pages_by_doc = pages_by_doc
            except Exception as exc:
                logger.warning("Failed to load persisted index from %s: %s", self.index_path, exc)
                self._documents = {}
                self._chunks_by_doc = {}
                self._pages_by_doc = {}

    def index_pdf_bytes(
        self,
        pdf_bytes: bytes,
        filename: str,
        is_sample: bool = False,
        doc_id: Optional[str] = None,
    ) -> DocumentInfo:
        """Parse, chunk, index, and persist a PDF document."""
        safe_name = Path(filename).name.strip() or "dokument.pdf"
        resolved_id = doc_id or uuid.uuid4().hex[:12]

        page_count, page_texts, chunks = process_pdf_with_pages(
            pdf_bytes=pdf_bytes,
            document_id=resolved_id,
            filename=safe_name,
        )

        doc_info = DocumentInfo(
            id=resolved_id,
            filename=safe_name,
            page_count=page_count,
            chunk_count=len(chunks),
            size_bytes=len(pdf_bytes),
            is_sample=is_sample,
            uploaded_at=_utc_now_iso(),
        )

        with self._lock:
            self._documents[doc_info.id] = doc_info
            self._chunks_by_doc[doc_info.id] = chunks
            self._pages_by_doc[doc_info.id] = page_texts
            self._persist()

        return doc_info

    def load_sample_documents(self) -> tuple[list[DocumentInfo], int]:
        """Load any sample PDFs from sample_docs_dir not yet indexed."""
        loaded_count = 0
        if not self.sample_docs_dir.exists():
            return self.list_documents(), 0

        pdf_files = sorted(self.sample_docs_dir.glob("*.pdf"))
        with self._lock:
            existing_filenames = {doc.filename for doc in self._documents.values()}

            for pdf_path in pdf_files:
                if pdf_path.name in existing_filenames:
                    continue
                try:
                    pdf_bytes = pdf_path.read_bytes()
                    sample_id = _sample_doc_id(pdf_path.name)
                    if sample_id in self._documents:
                        sample_id = f"{sample_id}-{uuid.uuid4().hex[:6]}"
                    self.index_pdf_bytes(
                        pdf_bytes=pdf_bytes,
                        filename=pdf_path.name,
                        is_sample=True,
                        doc_id=sample_id,
                    )
                    existing_filenames.add(pdf_path.name)
                    loaded_count += 1
                except Exception as exc:
                    logger.warning("Skipping sample PDF %s: %s", pdf_path.name, exc)

            return self.list_documents(), loaded_count

    def list_documents(self) -> list[DocumentInfo]:
        with self._lock:
            return list(self._documents.values())

    def get_document(self, doc_id: str) -> Optional[DocumentInfo]:
        with self._lock:
            return self._documents.get(doc_id)

    def get_document_pages_map(
        self,
        doc_id: str,
    ) -> Optional[tuple[DocumentInfo, dict[int, str]]]:
        """Return (DocumentInfo, {page_number: page_text}) for a document, or None if missing."""
        with self._lock:
            doc = self._documents.get(doc_id)
            if doc is None:
                return None
            page_map = self._pages_by_doc.get(doc_id)
            if not page_map:
                page_map = self._reconstruct_pages_from_chunks(
                    self._chunks_by_doc.get(doc_id, [])
                )
            return doc, dict(page_map)

    def get_page_content(self, doc_id: str, page_number: int) -> Optional[tuple[DocumentInfo, str]]:
        """Return (DocumentInfo, page_text) for a valid 1-indexed page, or None if missing/out of range."""
        with self._lock:
            doc = self._documents.get(doc_id)
            if doc is None or page_number < 1 or page_number > doc.page_count:
                return None
            page_map = self._pages_by_doc.get(doc_id, {})
            if page_number in page_map:
                return doc, page_map[page_number]
            # Fallback if page was missing from map but chunks exist.
            reconstructed = self._reconstruct_pages_from_chunks(
                self._chunks_by_doc.get(doc_id, [])
            )
            return doc, reconstructed.get(page_number, "")

    def delete_document(self, doc_id: str) -> bool:
        with self._lock:
            if doc_id not in self._documents:
                return False
            self._documents.pop(doc_id, None)
            self._chunks_by_doc.pop(doc_id, None)
            self._pages_by_doc.pop(doc_id, None)
            self._persist()
            return True

    def get_pages(
        self,
        document_ids: Optional[list[str]] = None,
    ) -> list[tuple[DocumentInfo, int, str]]:
        """Return (DocumentInfo, 1_indexed_page_number, page_text) tuples for phrase search."""
        with self._lock:
            if document_ids is None:
                target_ids = list(self._documents.keys())
            else:
                target_ids = list(dict.fromkeys(document_ids))

            result: list[tuple[DocumentInfo, int, str]] = []
            for doc_id in target_ids:
                doc = self._documents.get(doc_id)
                if doc is None:
                    continue
                page_map = self._pages_by_doc.get(doc_id)
                if not page_map:
                    page_map = self._reconstruct_pages_from_chunks(
                        self._chunks_by_doc.get(doc_id, [])
                    )
                for page_num in sorted(page_map.keys()):
                    text = page_map[page_num]
                    if text:
                        result.append((doc, page_num, text))
            return result

    def get_chunks(self, document_ids: Optional[list[str]] = None) -> list[ChunkRecord]:
        with self._lock:
            if document_ids is None:
                return [
                    chunk
                    for doc_chunks in self._chunks_by_doc.values()
                    for chunk in doc_chunks
                ]

            selected: list[ChunkRecord] = []
            for doc_id in dict.fromkeys(document_ids):
                selected.extend(self._chunks_by_doc.get(doc_id, []))
            return selected

    def count_documents(self) -> int:
        with self._lock:
            return len(self._documents)

    def get_stats(self) -> tuple[int, int, int]:
        """Return (documents_count, total_pages, total_chunks)."""
        with self._lock:
            docs = list(self._documents.values())
            total_pages = sum(d.page_count for d in docs)
            total_chunks = sum(d.chunk_count for d in docs)
            return len(docs), total_pages, total_chunks

    def clear(self) -> None:
        """Remove all indexed documents and update persistence."""
        with self._lock:
            self._documents.clear()
            self._chunks_by_doc.clear()
            self._pages_by_doc.clear()
            self._persist()
