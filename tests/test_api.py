"""In-process FastAPI REST API integration tests using TestClient (no open network ports)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import PROJECT_ROOT, Settings
from app.main import create_app
from scripts.generate_sample_pdfs import PageBlock, write_pdf


def _make_settings(
    tmp_path: Path,
    rate_limit_per_minute: int = 10,
    rate_limit_per_day: int = 100,
    max_upload_mb: int = 1,
    auto_load_samples: bool = True,
) -> Settings:
    return Settings(
        llm_provider="demo",
        rate_limit_per_minute=rate_limit_per_minute,
        rate_limit_per_day=rate_limit_per_day,
        max_upload_mb=max_upload_mb,
        data_dir=str(tmp_path / "data"),
        sample_docs_dir=str(PROJECT_ROOT / "sample_docs"),
        auto_load_samples=auto_load_samples,
    )


def _create_custom_pdf_bytes(tmp_path: Path, filename: str = "Polityka_URLOP.pdf") -> bytes:
    pdf_path = tmp_path / filename
    write_pdf(
        output_path=pdf_path,
        title="Polityka Urlopowa 2026",
        author="Dział HR",
        doc_header="Polityka Urlopowa 2026",
        pages=[
            [
                PageBlock("Polityka Urlopowa 2026", "title"),
                PageBlock(
                    "Każdy pracownik otrzymuje 2 dodatkowe dni urlopu szkoleniowego rocznie.",
                    "body",
                ),
            ],
            [
                PageBlock("Wnioski urlopowe", "heading"),
                PageBlock(
                    "Wniosek o urlop wypoczynkowy powyżej 5 dni należy złożyć minimum 14 dni wcześniej.",
                    "body",
                ),
            ],
        ],
    )
    return pdf_path.read_bytes()


def test_root_static_health_status_and_sample_documents(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    with TestClient(app) as client:
        # GET / serves static/index.html
        root_resp = client.get("/")
        assert root_resp.status_code == 200
        assert "text/html" in root_resp.headers["content-type"]
        assert "/static/app.js" in root_resp.text

        # Static assets are mounted cleanly
        js_resp = client.get("/static/app.js")
        assert js_resp.status_code == 200
        css_resp = client.get("/static/styles.css")
        assert css_resp.status_code == 200

        # GET /api/health
        health = client.get("/api/health")
        assert health.status_code == 200
        hdata = health.json()
        assert hdata["status"] == "ok"
        assert hdata["mode"] == "demo"
        assert hdata["documents_count"] == 2
        assert hdata["version"]

        # GET /api/status
        status = client.get("/api/status")
        assert status.status_code == 200
        sdata = status.json()
        assert sdata["mode"] == "demo"
        assert sdata["documents_count"] == 2
        assert sdata["total_pages"] == 7
        assert sdata["total_chunks"] >= 7
        assert sdata["rate_limit"]["limit_per_minute"] == 10
        assert sdata["rate_limit"]["remaining_minute"] == 10

        # GET /api/documents
        docs_resp = client.get("/api/documents")
        assert docs_resp.status_code == 200
        docs = docs_resp.json()["documents"]
        assert len(docs) == 2
        by_name = {d["filename"]: d for d in docs}
        assert by_name["Cennik_Uslug_IT_2026.pdf"]["page_count"] == 3
        assert by_name["Cennik_Uslug_IT_2026.pdf"]["is_sample"] is True
        assert by_name["Regulamin_i_Procedury_Firmowe.pdf"]["page_count"] == 4
        assert by_name["Regulamin_i_Procedury_Firmowe.pdf"]["is_sample"] is True


def test_upload_validation_and_lifecycle(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, max_upload_mb=1, rate_limit_per_minute=20))
    with TestClient(app) as client:
        # 1. Non-PDF extension -> 400
        bad_ext = client.post(
            "/api/documents/upload",
            files={"file": ("notatka.txt", b"%PDF-1.4 fake", "text/plain")},
        )
        assert bad_ext.status_code == 400

        # 2. Fake PDF without %PDF- magic bytes -> 400
        fake_pdf = client.post(
            "/api/documents/upload",
            files={"file": ("fake.pdf", b"<html>not really a pdf</html>", "application/pdf")},
        )
        assert fake_pdf.status_code == 400

        # 3. Corrupted PDF with valid header -> 400
        corrupt_pdf = client.post(
            "/api/documents/upload",
            files={"file": ("broken.pdf", b"%PDF-1.4\ngarbage-bytes", "application/pdf")},
        )
        assert corrupt_pdf.status_code == 400

        # 4. Oversized file (> 1 MB) -> 413
        oversized_bytes = b"%PDF-1.4\n" + (b"A" * (1024 * 1024 + 128))
        too_big = client.post(
            "/api/documents/upload",
            files={"file": ("huge.pdf", oversized_bytes, "application/pdf")},
        )
        assert too_big.status_code == 413

        # 5. Valid PDF -> 201 + indexed & searchable on exact page 2
        valid_bytes = _create_custom_pdf_bytes(tmp_path)
        uploaded = client.post(
            "/api/documents/upload",
            files={"file": ("Polityka_URLOP.pdf", valid_bytes, "application/pdf")},
        )
        assert uploaded.status_code == 201
        assert "X-RateLimit-Limit" in uploaded.headers
        assert "X-RateLimit-Remaining" in uploaded.headers
        assert "X-RateLimit-Reset" in uploaded.headers

        udata = uploaded.json()
        doc_id = udata["document"]["id"]
        assert udata["document"]["filename"] == "Polityka_URLOP.pdf"
        assert udata["document"]["page_count"] == 2
        assert udata["document"]["is_sample"] is False
        assert udata["message"]

        # Query only the uploaded document for page 2 content
        ask = client.post(
            "/api/ask",
            json={
                "question": "Ile dni wcześniej należy złożyć wniosek o urlop wypoczynkowy?",
                "document_ids": [doc_id],
                "top_k": 3,
            },
        )
        assert ask.status_code == 200
        adata = ask.json()
        assert adata["found_in_documents"] is True
        assert adata["citations"][0]["document_id"] == doc_id
        assert adata["citations"][0]["page_number"] == 2

        # 6. DELETE uploaded document -> 200, second delete -> 404
        deleted = client.delete(f"/api/documents/{doc_id}")
        assert deleted.status_code == 200
        assert deleted.json() == {"deleted": True, "id": doc_id}

        deleted_again = client.delete(f"/api/documents/{doc_id}")
        assert deleted_again.status_code == 404


def test_ask_grounded_answer_citations_filter_and_not_found(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, rate_limit_per_minute=20))
    with TestClient(app) as client:
        docs = client.get("/api/documents").json()["documents"]
        cennik_id = next(d["id"] for d in docs if d["filename"] == "Cennik_Uslug_IT_2026.pdf")
        regulamin_id = next(d["id"] for d in docs if d["filename"] == "Regulamin_i_Procedury_Firmowe.pdf")

        # Grounded Polish query across all docs
        resp = client.post(
            "/api/ask",
            json={
                "question": "Ile kosztuje pakiet Enterprise i jaki ma SLA?",
                "document_ids": None,
                "top_k": 4,
            },
        )
        assert resp.status_code == 200
        assert resp.headers["X-RateLimit-Limit"] == "20"
        assert int(resp.headers["X-RateLimit-Remaining"]) == 19
        assert "X-RateLimit-Reset" in resp.headers

        body = resp.json()
        assert body["found_in_documents"] is True
        assert body["mode"] == "demo"
        assert body["model_used"]
        assert len(body["citations"]) >= 1
        assert body["citations"][0]["filename"] == "Cennik_Uslug_IT_2026.pdf"
        assert body["citations"][0]["page_number"] == 1
        assert "[Cennik_Uslug_IT_2026.pdf, str. 1]" in body["answer"]

        # Respects document_ids filter (only Regulamin)
        filtered = client.post(
            "/api/ask",
            json={
                "question": "W jakich godzinach działa wsparcie techniczne?",
                "document_ids": [regulamin_id],
                "top_k": 4,
            },
        )
        assert filtered.status_code == 200
        fdata = filtered.json()
        assert fdata["found_in_documents"] is True
        assert all(c["document_id"] == regulamin_id for c in fdata["citations"])
        assert fdata["citations"][0]["page_number"] == 4

        # Cross-document filter returns found_in_documents=False
        wrong_scope = client.post(
            "/api/ask",
            json={
                "question": "Jakie są etapy onboardingu nowego pracownika?",
                "document_ids": [cennik_id],
                "top_k": 4,
            },
        )
        assert wrong_scope.status_code == 200
        wdata = wrong_scope.json()
        assert wdata["found_in_documents"] is False
        assert wdata["citations"] == []

        # Out-of-scope query returns found_in_documents=False
        oos = client.post(
            "/api/ask",
            json={
                "question": "Jak upiec sernik krakowski z rodzynkami?",
                "document_ids": None,
                "top_k": 4,
            },
        )
        assert oos.status_code == 200
        odata = oos.json()
        assert odata["found_in_documents"] is False
        assert odata["citations"] == []

        # Validation: too short question -> 422
        short_q = client.post("/api/ask", json={"question": "a"})
        assert short_q.status_code == 422

        # BYOK header validation (invalid provider / missing API key -> 400)
        bad_prov = client.post(
            "/api/ask",
            json={"question": "Ile kosztuje pakiet Enterprise?"},
            headers={"X-LLM-Provider": "invalid-provider"},
        )
        assert bad_prov.status_code == 400

        missing_key = client.post(
            "/api/ask",
            json={"question": "Ile kosztuje pakiet Enterprise?"},
            headers={"X-LLM-Provider": "gemini"},
        )
        assert missing_key.status_code == 400


def test_ask_rate_limiting_returns_429_with_headers_and_ip_isolation(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, rate_limit_per_minute=3, rate_limit_per_day=50))
    with TestClient(app) as client:
        ip_a = {"X-Forwarded-For": "198.51.100.10"}
        ip_b = {"X-Forwarded-For": "198.51.100.20"}

        for idx in range(3):
            r = client.post(
                "/api/ask",
                json={"question": "Czy przysługuje rabat przy płatności rocznej?"},
                headers=ip_a,
            )
            assert r.status_code == 200
            assert r.headers["X-RateLimit-Limit"] == "3"
            assert r.headers["X-RateLimit-Remaining"] == str(2 - idx)

        # 4th request from IP A triggers HTTP 429 with Retry-After & structured JSON body
        blocked = client.post(
            "/api/ask",
            json={"question": "Czy przysługuje rabat przy płatności rocznej?"},
            headers=ip_a,
        )
        assert blocked.status_code == 429
        assert "Retry-After" in blocked.headers
        assert int(blocked.headers["Retry-After"]) >= 1
        assert blocked.headers["X-RateLimit-Limit"] == "3"
        assert blocked.headers["X-RateLimit-Remaining"] == "0"
        assert "X-RateLimit-Reset" in blocked.headers

        bdata = blocked.json()
        assert "detail" in bdata
        assert bdata["retry_after_seconds"] >= 1
        assert bdata["rate_limit"]["remaining_minute"] == 0

        # IP B is unaffected and succeeds
        ok_b = client.post(
            "/api/ask",
            json={"question": "Czy przysługuje rabat przy płatności rocznej?"},
            headers=ip_b,
        )
        assert ok_b.status_code == 200
        assert ok_b.headers["X-RateLimit-Remaining"] == "2"


def test_delete_and_reload_sample_documents(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, auto_load_samples=False))
    with TestClient(app) as client:
        assert client.get("/api/documents").json()["documents"] == []

        loaded = client.post("/api/documents/load-samples")
        assert loaded.status_code == 200
        ldata = loaded.json()
        assert ldata["loaded_count"] == 2
        assert len(ldata["documents"]) == 2

        # Second call is idempotent
        loaded_again = client.post("/api/documents/load-samples")
        assert loaded_again.status_code == 200
        assert loaded_again.json()["loaded_count"] == 0

        # Delete one sample and reload only the missing one
        first_id = ldata["documents"][0]["id"]
        assert client.delete(f"/api/documents/{first_id}").status_code == 200
        assert len(client.get("/api/documents").json()["documents"]) == 1

        reloaded = client.post("/api/documents/load-samples")
        assert reloaded.status_code == 200
        assert reloaded.json()["loaded_count"] == 1
        assert len(reloaded.json()["documents"]) == 2
