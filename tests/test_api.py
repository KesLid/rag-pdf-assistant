"""In-process FastAPI REST API integration tests using TestClient (no open network ports)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import PROJECT_ROOT, Settings
from app.main import create_app
from app.storage import DocumentStorage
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
        demo_resp = client.get("/static/demo_adapter.js")
        assert demo_resp.status_code == 200
        css_resp = client.get("/static/styles.css")
        assert css_resp.status_code == 200

        # GET /api/health
        health = client.get("/api/health")
        assert health.status_code == 200
        hdata = health.json()
        assert hdata["status"] == "ok"
        assert hdata["mode"] == "demo"
        assert hdata["documents_count"] == 3
        assert hdata["version"] == "1.3.0"

        # GET /api/status
        status = client.get("/api/status")
        assert status.status_code == 200
        sdata = status.json()
        assert sdata["mode"] == "demo"
        assert sdata["documents_count"] == 3
        assert sdata["total_pages"] == 10
        assert sdata["total_chunks"] >= 10
        assert sdata["rate_limit"]["limit_per_minute"] == 10
        assert sdata["rate_limit"]["remaining_minute"] == 10

        # GET /api/documents
        docs_resp = client.get("/api/documents")
        assert docs_resp.status_code == 200
        docs = docs_resp.json()["documents"]
        assert len(docs) == 3
        by_name = {d["filename"]: d for d in docs}
        assert by_name["Cennik_Uslug_IT_2026.pdf"]["page_count"] == 3
        assert by_name["Cennik_Uslug_IT_2026.pdf"]["is_sample"] is True
        assert by_name["Regulamin_i_Procedury_Firmowe.pdf"]["page_count"] == 4
        assert by_name["Regulamin_i_Procedury_Firmowe.pdf"]["is_sample"] is True
        assert by_name["Polityka_Bezpieczenstwa_i_RODO_2026.pdf"]["page_count"] == 3
        assert by_name["Polityka_Bezpieczenstwa_i_RODO_2026.pdf"]["is_sample"] is True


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
        assert isinstance(body["latency_ms"], (int, float)) and body["latency_ms"] >= 0.0
        assert isinstance(body["searched_chunks"], int) and body["searched_chunks"] >= 10
        assert 0.0 < body["confidence_score"] <= 1.0
        assert body["confidence_level"] in ("high", "medium", "low")
        assert 1 <= len(body["suggested_followups"]) <= 3
        all_searched = body["searched_chunks"]
        assert len(body["citations"]) >= 1
        assert body["citations"][0]["filename"] == "Cennik_Uslug_IT_2026.pdf"
        assert body["citations"][0]["page_number"] == 1
        assert "[Cennik_Uslug_IT_2026.pdf, str. 1]" in body["answer"]

        # Respects document_ids filter (only Regulamin) and searched_chunks reflects filter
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
        assert 0 < fdata["searched_chunks"] < all_searched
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
        assert oos.status_code == 200
        assert odata["found_in_documents"] is False
        assert odata["citations"] == []
        assert odata["confidence_score"] == 0.0
        assert odata["confidence_level"] == "none"
        assert odata["suggested_followups"] == []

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
        assert ldata["loaded_count"] == 3
        assert len(ldata["documents"]) == 3

        # Second call is idempotent
        loaded_again = client.post("/api/documents/load-samples")
        assert loaded_again.status_code == 200
        assert loaded_again.json()["loaded_count"] == 0

        # Delete one sample and reload only the missing one
        first_id = ldata["documents"][0]["id"]
        assert client.delete(f"/api/documents/{first_id}").status_code == 200
        assert len(client.get("/api/documents").json()["documents"]) == 2

        reloaded = client.post("/api/documents/load-samples")
        assert reloaded.status_code == 200
        assert reloaded.json()["loaded_count"] == 1
        assert len(reloaded.json()["documents"]) == 3


def test_page_inspector_endpoint_and_legacy_index_compat(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, rate_limit_per_minute=20))
    with TestClient(app) as client:
        docs = client.get("/api/documents").json()["documents"]
        rodo_doc = next(d for d in docs if d["filename"] == "Polityka_Bezpieczenstwa_i_RODO_2026.pdf")
        rodo_id = rodo_doc["id"]

        # Valid page inspection on 3rd sample PDF (pages 1, 2, 3)
        p1 = client.get(f"/api/documents/{rodo_id}/pages/1")
        assert p1.status_code == 200
        p1_data = p1.json()
        assert p1_data["document_id"] == rodo_id
        assert p1_data["filename"] == "Polityka_Bezpieczenstwa_i_RODO_2026.pdf"
        assert p1_data["page_number"] == 1
        assert p1_data["total_pages"] == 3
        assert "iod@cloudcraft.pl" in p1_data["text"]

        p2 = client.get(f"/api/documents/{rodo_id}/pages/2")
        assert p2.status_code == 200
        assert "AES-256" in p2.json()["text"]
        assert "TLS 1.3" in p2.json()["text"]

        p3 = client.get(f"/api/documents/{rodo_id}/pages/3")
        assert p3.status_code == 200
        assert "72 godzin" in " ".join(p3.json()["text"].split())

        # Out-of-bounds page numbers and unknown doc_id -> 404
        assert client.get(f"/api/documents/{rodo_id}/pages/0").status_code == 404
        assert client.get(f"/api/documents/{rodo_id}/pages/-1").status_code == 404
        assert client.get(f"/api/documents/{rodo_id}/pages/4").status_code == 404
        assert client.get("/api/documents/nonexistent-doc/pages/1").status_code == 404

        # Works for newly uploaded custom PDFs as well
        custom_bytes = _create_custom_pdf_bytes(tmp_path, "Custom_Inspector.pdf")
        up = client.post(
            "/api/documents/upload",
            files={"file": ("Custom_Inspector.pdf", custom_bytes, "application/pdf")},
        )
        assert up.status_code == 201
        custom_id = up.json()["document"]["id"]
        custom_p2 = client.get(f"/api/documents/{custom_id}/pages/2")
        assert custom_p2.status_code == 200
        assert custom_p2.json()["total_pages"] == 2
        assert "14 dni" in " ".join(custom_p2.json()["text"].split())

    # Legacy index.json backward-compatibility (strip "pages" key and reload)
    index_file = tmp_path / "data" / "index.json"
    raw = json.loads(index_file.read_text(encoding="utf-8"))
    raw.pop("pages", None)
    index_file.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")

    reloaded_storage = DocumentStorage(
        data_dir=tmp_path / "data",
        sample_docs_dir=PROJECT_ROOT / "sample_docs",
    )
    reloaded_storage.load_from_disk()
    reconstructed = reloaded_storage.get_page_content(rodo_id, 2)
    assert reconstructed is not None
    assert "AES-256" in reconstructed[1]


def test_full_text_phrase_search_and_analytics_endpoints(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, rate_limit_per_minute=2, rate_limit_per_day=50))
    with TestClient(app) as client:
        # Initial analytics snapshot is zeroed
        init_a = client.get("/api/analytics")
        assert init_a.status_code == 200
        adata0 = init_a.json()
        assert adata0["total_queries"] == 0
        assert adata0["grounded_queries"] == 0
        assert adata0["ungrounded_queries"] == 0
        assert adata0["grounding_rate_pct"] == 0.0
        assert adata0["rate_limited_requests"] == 0
        assert adata0["search_queries"] == 0
        assert adata0["top_cited_documents"] == []
        assert adata0["uptime_seconds"] >= 0

        docs = client.get("/api/documents").json()["documents"]
        cennik_id = next(d["id"] for d in docs if d["filename"] == "Cennik_Uslug_IT_2026.pdf")
        rodo_id = next(d["id"] for d in docs if d["filename"] == "Polityka_Bezpieczenstwa_i_RODO_2026.pdf")

        # POST /api/search — diacritic-insensitive phrase search does NOT consume /api/ask quota
        s1 = client.post(
            "/api/search",
            json={"query": "platnosci rocznej", "document_ids": None, "limit": 20},
        )
        assert s1.status_code == 200
        s1_data = s1.json()
        assert s1_data["query"] == "platnosci rocznej"
        assert s1_data["total_matches"] >= 1
        assert s1_data["latency_ms"] >= 0.0
        assert any(
            h["filename"] == "Cennik_Uslug_IT_2026.pdf" and h["page_number"] == 3
            for h in s1_data["results"]
        )

        # Filtered & deduplicated search
        s2 = client.post(
            "/api/search",
            json={"query": "AES-256", "document_ids": [rodo_id, rodo_id], "limit": 5},
        )
        assert s2.status_code == 200
        s2_data = s2.json()
        assert len(s2_data["results"]) == 1
        assert s2_data["results"][0]["document_id"] == rodo_id
        assert s2_data["results"][0]["page_number"] == 2

        # Filter excluding matching doc -> 0 results
        s3 = client.post(
            "/api/search",
            json={"query": "AES-256", "document_ids": [cennik_id], "limit": 5},
        )
        assert s3.status_code == 200
        assert s3.json()["total_matches"] == 0
        assert s3.json()["results"] == []

        # Validation: too short / blank -> 422
        assert client.post("/api/search", json={"query": "a"}).status_code == 422
        assert client.post("/api/search", json={"query": "   "}).status_code == 422

        # Quota still full (2/2) after 3 search calls!
        assert client.get("/api/status").json()["rate_limit"]["remaining_minute"] == 2

        # Perform 1 grounded ask + 1 ungrounded ask + 1 rate-limited (429) ask
        r_ok = client.post(
            "/api/ask",
            json={"question": "Ile kosztuje pakiet Enterprise i jaki ma SLA?"},
        )
        assert r_ok.status_code == 200 and r_ok.json()["found_in_documents"] is True

        r_oos = client.post(
            "/api/ask",
            json={"question": "Jaki jest przepis na szarlotkę z cynamonem?"},
        )
        assert r_oos.status_code == 200 and r_oos.json()["found_in_documents"] is False

        r_429 = client.post(
            "/api/ask",
            json={"question": "Czy przysługuje rabat roczny?"},
        )
        assert r_429.status_code == 429

        # Verify GET /api/analytics reflects exact counts and stores zero PII / query text
        final_a = client.get("/api/analytics")
        assert final_a.status_code == 200
        adata = final_a.json()
        assert adata["total_queries"] == 2
        assert adata["grounded_queries"] == 1
        assert adata["ungrounded_queries"] == 1
        assert adata["grounding_rate_pct"] == 50.0
        assert adata["rate_limited_requests"] == 1
        assert adata["search_queries"] == 3
        assert adata["avg_latency_ms"] >= 0.0
        assert len(adata["top_cited_documents"]) >= 1
        assert adata["top_cited_documents"][0]["filename"] == "Cennik_Uslug_IT_2026.pdf"
        assert adata["top_cited_documents"][0]["citations_count"] >= 1

        # Zero PII / zero raw question text stored inside SessionAnalytics state
        serialized_state = str(app.state.analytics.__dict__)
        assert "szarlotk" not in serialized_state
        assert "Enterprise" not in serialized_state


def test_document_summary_endpoint(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, rate_limit_per_minute=20))
    with TestClient(app) as client:
        docs = client.get("/api/documents").json()["documents"]
        assert len(docs) == 3

        valid_categories = {"kwota", "procent", "termin", "kontakt", "standard"}
        for doc in docs:
            resp = client.get(f"/api/documents/{doc['id']}/summary")
            assert resp.status_code == 200
            data = resp.json()
            assert data["document_id"] == doc["id"]
            assert data["filename"] == doc["filename"]
            assert data["page_count"] == doc["page_count"]
            assert data["word_count"] > 50
            assert data["estimated_read_minutes"] >= 1
            assert 1 <= len(data["key_highlights"]) <= 8
            assert 1 <= len(data["extracted_facts"]) <= 12
            assert all(f["category"] in valid_categories for f in data["extracted_facts"])
            assert all(1 <= f["page_number"] <= doc["page_count"] for f in data["extracted_facts"])
            assert len(data["suggested_questions"]) == 3

        # 404 on nonexistent document
        missing = client.get("/api/documents/does-not-exist/summary")
        assert missing.status_code == 404

        # Works for newly uploaded custom PDFs as well
        custom_bytes = _create_custom_pdf_bytes(tmp_path, "Custom_Summary.pdf")
        up = client.post(
            "/api/documents/upload",
            files={"file": ("Custom_Summary.pdf", custom_bytes, "application/pdf")},
        )
        assert up.status_code == 201
        cid = up.json()["document"]["id"]
        csum = client.get(f"/api/documents/{cid}/summary")
        assert csum.status_code == 200
        cdata = csum.json()
        assert cdata["page_count"] == 2
        assert len(cdata["suggested_questions"]) == 3


def test_cross_document_compare_endpoint_and_rate_limiting(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, rate_limit_per_minute=3, rate_limit_per_day=50))
    with TestClient(app) as client:
        docs = client.get("/api/documents").json()["documents"]
        cennik_id = next(d["id"] for d in docs if d["filename"] == "Cennik_Uslug_IT_2026.pdf")

        # 1. Cross-document compare across all 3 documents
        r1 = client.post(
            "/api/compare",
            json={
                "question": "Jakie są zasady bezpieczeństwa, RODO, MFA i zgłaszania naruszeń?",
                "document_ids": None,
                "top_k_per_doc": 2,
            },
        )
        assert r1.status_code == 200
        assert r1.headers["X-RateLimit-Limit"] == "3"
        assert r1.headers["X-RateLimit-Remaining"] == "2"
        assert "X-RateLimit-Reset" in r1.headers

        d1 = r1.json()
        assert d1["compared_count"] == 3
        assert d1["matched_documents"] >= 1
        assert d1["latency_ms"] >= 0.0
        assert len(d1["items"]) == 3

        # Found items sorted first by confidence_score desc, then unmatched items
        found_flags = [it["found"] for it in d1["items"]]
        assert found_flags == sorted(found_flags, reverse=True)
        found_scores = [it["confidence_score"] for it in d1["items"] if it["found"]]
        assert found_scores == sorted(found_scores, reverse=True)
        for it in d1["items"]:
            if not it["found"]:
                assert it["citations"] == []
                assert it["confidence_level"] == "none"
                assert "Brak wzmianki" in it["summary"]

        # 2. Filtered & deduplicated document_ids
        r2 = client.post(
            "/api/compare",
            json={
                "question": "Ile kosztuje pakiet Enterprise?",
                "document_ids": [cennik_id, cennik_id],
                "top_k_per_doc": 2,
            },
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["compared_count"] == 1
        assert d2["matched_documents"] == 1
        assert d2["items"][0]["document_id"] == cennik_id

        # 3. Validation error on blank/short question (does not burn quota)
        assert client.post("/api/compare", json={"question": "a"}).status_code == 422
        assert client.post("/api/compare", json={"question": "   "}).status_code == 422

        # 4. 3rd request succeeds, 4th triggers HTTP 429 + Retry-After + analytics counter
        r3 = client.post("/api/compare", json={"question": "Ile wynosi podatek VAT?"})
        assert r3.status_code == 200
        assert r3.headers["X-RateLimit-Remaining"] == "0"

        r4 = client.post("/api/compare", json={"question": "Ile wynosi podatek VAT?"})
        assert r4.status_code == 429
        assert "Retry-After" in r4.headers
        assert int(r4.headers["Retry-After"]) >= 1
        b4 = r4.json()
        assert b4["retry_after_seconds"] >= 1
        assert b4["rate_limit"]["remaining_minute"] == 0

        # Analytics records compare queries and 429 lockout
        an = client.get("/api/analytics").json()
        assert an["total_queries"] == 3
        assert an["rate_limited_requests"] == 1

    # 5. Empty store returns clean 200 with compared_count=0
    empty_app = create_app(_make_settings(tmp_path / "empty", auto_load_samples=False))
    with TestClient(empty_app) as empty_client:
        rempty = empty_client.post("/api/compare", json={"question": "Czy jest cennik?"})
        assert rempty.status_code == 200
        ed = rempty.json()
        assert ed["compared_count"] == 0
        assert ed["matched_documents"] == 0
        assert ed["items"] == []



