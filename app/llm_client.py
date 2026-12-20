"""Multi-mode grounded LLM client (demo extractive mode, Google Gemini, OpenAI)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import httpx

from app.config import DEMO_MODEL_NAME, VALID_PROVIDERS, Settings
from app.models import Citation
from app.rag_engine import RetrievedChunk, tokenize_content_words, tokenize_terms

NOT_FOUND_ANSWER_PL = (
    "Nie znaleziono odpowiedzi na to pytanie w przesłanych dokumentach. "
    "Spróbuj doprecyzować zapytanie lub wgraj plik PDF zawierający szukane informacje."
)

NOT_FOUND_SENTINEL = "BRAK_INFORMACJI_W_DOKUMENTACH"

GROUNDED_SYSTEM_PROMPT = (
    "Jesteś precyzyjnym asystentem AI do analizy dokumentacji PDF (RAG). "
    "Odpowiadasz WYŁĄCZNIE na podstawie dostarczonych fragmentów dokumentów.\n"
    "Zasady obowiązkowe:\n"
    "1. Każde twierdzenie popieraj dokładnym odniesieniem w formacie [NazwaPliku.pdf, str. X].\n"
    "2. NIE wymyślaj żadnych liczb, cen, terminów ani zasad, których nie ma w kontekście.\n"
    "3. Jeśli dostarczone fragmenty nie zawierają odpowiedzi na pytanie, odpowiedz dokładnie frazą: "
    f"{NOT_FOUND_SENTINEL} — a następnie krótko wyjaśnij, jakich informacji brakuje w dokumentach.\n"
    "4. Odpowiadaj zwięźle, konkretnie i po polsku (chyba że pytanie zadano w innym języku)."
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ0-9])")
_SOFT_WRAP_RE = re.compile(r"(?<![.!?:])\n(?!\s*(?:•|-|\*|\d+\.\s))")
_FACT_SIGNAL_RE = re.compile(
    r"\d+|%|PLN|EUR|VAT|SLA|MFA|2FA|VPN|24/7|AES|TLS|RODO|UODO|IOD|FIDO2|GDPR",
    re.IGNORECASE,
)


class LLMClientError(Exception):
    """Safe error raised when provider configuration or upstream API fails."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class GenerationResult:
    """Result produced by the LLM client."""

    answer: str
    found_in_documents: bool
    mode: str
    model_used: str


class MultiModeLLMClient:
    """Generates grounded, page-cited answers in demo, Gemini, or OpenAI mode."""

    def __init__(self, settings: Settings, timeout_seconds: float = 30.0) -> None:
        self.settings = settings
        self.timeout_seconds = timeout_seconds

    def resolve_provider(
        self,
        override_provider: Optional[str] = None,
        override_api_key: Optional[str] = None,
    ) -> tuple[str, str, str]:
        """Resolve (provider, model_name, api_key) for a single request without persisting keys."""
        raw_override = (override_provider or "").strip().lower()
        key_override = (override_api_key or "").strip()

        if raw_override:
            if raw_override not in VALID_PROVIDERS:
                raise LLMClientError(
                    f"Nieobsługiwany dostawca LLM: '{raw_override}'. Dozwolone wartości: demo, gemini, openai.",
                    status_code=400,
                )
            provider = raw_override
        else:
            provider = self.settings.effective_provider

        if provider == "demo":
            return "demo", DEMO_MODEL_NAME, ""

        if provider == "gemini":
            api_key = key_override or self.settings.gemini_api_key
            if not api_key:
                raise LLMClientError(
                    "Wybrano tryb Gemini, ale nie podano klucza API (X-API-Key ani GEMINI_API_KEY).",
                    status_code=400,
                )
            return "gemini", self.settings.gemini_model, api_key

        if provider == "openai":
            api_key = key_override or self.settings.openai_api_key
            if not api_key:
                raise LLMClientError(
                    "Wybrano tryb OpenAI, ale nie podano klucza API (X-API-Key ani OPENAI_API_KEY).",
                    status_code=400,
                )
            return "openai", self.settings.openai_model, api_key

        return "demo", DEMO_MODEL_NAME, ""

    @staticmethod
    def _build_context_block(hits: list[RetrievedChunk]) -> str:
        sections: list[str] = []
        for idx, hit in enumerate(hits, start=1):
            c = hit.chunk
            sections.append(
                f"--- FRAGMENT {idx} [Źródło: {c.filename}, str. {c.page_number}] ---\n"
                f"{c.text}"
            )
        return "\n\n".join(sections)

    @staticmethod
    def _extract_sentences(chunk_text: str) -> list[str]:
        """Reflow soft-wrapped PDF lines and split into complete sentences/bullet statements."""
        reflowed = _SOFT_WRAP_RE.sub(" ", chunk_text.strip())
        sentences: list[str] = []
        for block in reflowed.split("\n"):
            block = block.strip()
            if not block:
                continue
            for part in _SENTENCE_SPLIT_RE.split(block):
                cleaned = re.sub(r"\s+", " ", part).strip(" \t•-")
                if len(cleaned) >= 24:
                    sentences.append(cleaned)
        return sentences

    @classmethod
    def _synthesize_demo_answer(cls, question: str, hits: list[RetrievedChunk]) -> str:
        """Build a clean, deterministic, strictly extractive Polish answer with exact page citations."""
        query_stems = set(tokenize_content_words(question))
        query_terms = set(tokenize_terms(question, include_synonyms=True))

        # Rank complete sentences across top hits by relevance and informational density.
        scored_lines: list[tuple[float, int, str, str, int]] = []
        seen_normalized: set[str] = set()

        for hit_rank, hit in enumerate(hits):
            for seg in cls._extract_sentences(hit.chunk.text):
                norm_key = seg.lower()
                if norm_key in seen_normalized:
                    continue
                seen_normalized.add(norm_key)

                # Skip boilerplate running headers, subtitles with pipe separators, and footers.
                if (
                    "dokument demonstracyjny" in norm_key
                    or norm_key.startswith("strona ")
                    or " | " in seg
                    or seg.startswith("|")
                ):
                    continue

                seg_stems = set(tokenize_content_words(seg))
                seg_terms = set(tokenize_terms(seg, include_synonyms=True))
                direct_overlap = len(seg_stems & query_stems)
                syn_overlap = len(
                    {t for t in (seg_terms & query_terms) if t.startswith("syn_")}
                )
                if direct_overlap == 0 and syn_overlap == 0 and hit_rank > 0:
                    continue

                fact_bonus = 1.2 if _FACT_SIGNAL_RE.search(seg) else 0.0
                length_bonus = 0.35 if len(seg) >= 42 else -0.6
                lead_in_penalty = -1.5 if seg.endswith(":") else 0.0
                seg_score = (
                    (direct_overlap * 2.2)
                    + (syn_overlap * 1.1)
                    + (hit.score * 1.5)
                    + fact_bonus
                    + length_bonus
                    + lead_in_penalty
                    - (hit_rank * 0.15)
                )
                scored_lines.append(
                    (seg_score, hit_rank, seg, hit.chunk.filename, hit.chunk.page_number)
                )

        scored_lines.sort(key=lambda item: item[0], reverse=True)

        selected: list[tuple[str, str, int]] = []
        for _, _, seg, filename, page_num in scored_lines:
            if len(selected) >= 4:
                break
            display_seg = seg if len(seg) <= 340 else seg[:339].rstrip() + "…"
            selected.append((display_seg, filename, page_num))

        if not selected:
            for hit in hits[:2]:
                selected.append((hit.excerpt, hit.chunk.filename, hit.chunk.page_number))

        bullet_lines = [
            f"• {seg} [{filename}, str. {page_num}]"
            for seg, filename, page_num in selected
        ]

        return (
            "Na podstawie przesłanych dokumentów znaleziono następujące informacje:\n\n"
            + "\n".join(bullet_lines)
        )

    @classmethod
    def synthesize_comparison_summary(
        cls,
        question: str,
        hits: list[RetrievedChunk],
        max_points: int = 2,
    ) -> str:
        """Build a concise extractive summary for a single document inside /api/compare."""
        if not hits:
            return "Brak wzmianki w tym dokumencie."

        query_stems = set(tokenize_content_words(question))
        query_terms = set(tokenize_terms(question, include_synonyms=True))
        scored: list[tuple[float, str, int]] = []
        seen: set[str] = set()

        for hit_rank, hit in enumerate(hits):
            for seg in cls._extract_sentences(hit.chunk.text):
                norm_key = seg.lower()
                if norm_key in seen:
                    continue
                seen.add(norm_key)
                if (
                    "dokument demonstracyjny" in norm_key
                    or norm_key.startswith("strona ")
                    or " | " in seg
                    or seg.startswith("|")
                ):
                    continue
                seg_stems = set(tokenize_content_words(seg))
                seg_terms = set(tokenize_terms(seg, include_synonyms=True))
                direct_overlap = len(seg_stems & query_stems)
                syn_overlap = len(
                    {t for t in (seg_terms & query_terms) if t.startswith("syn_")}
                )
                if direct_overlap == 0 and syn_overlap == 0 and hit_rank > 0:
                    continue
                fact_bonus = 1.2 if _FACT_SIGNAL_RE.search(seg) else 0.0
                length_bonus = 0.35 if len(seg) >= 42 else -0.6
                lead_in_penalty = -1.5 if seg.endswith(":") else 0.0
                score = (
                    (direct_overlap * 2.2)
                    + (syn_overlap * 1.1)
                    + (hit.score * 1.5)
                    + fact_bonus
                    + length_bonus
                    + lead_in_penalty
                    - (hit_rank * 0.15)
                )
                scored.append((score, seg, hit.chunk.page_number))

        scored.sort(key=lambda item: item[0], reverse=True)
        selected: list[str] = []
        for _, seg, page_num in scored[:max_points]:
            clipped = seg if len(seg) <= 260 else seg[:259].rstrip() + "…"
            selected.append(f"{clipped} [str. {page_num}]")

        if not selected:
            top = hits[0]
            excerpt = top.excerpt if len(top.excerpt) <= 260 else top.excerpt[:259].rstrip() + "…"
            selected.append(f"{excerpt} [str. {top.chunk.page_number}]")

        return "\n".join(f"• {line}" for line in selected) if len(selected) > 1 else selected[0]

    async def _call_gemini(
        self,
        question: str,
        context_block: str,
        model: str,
        api_key: str,
    ) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "systemInstruction": {
                "parts": [{"text": GROUNDED_SYSTEM_PROMPT}],
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": (
                                f"Pytanie użytkownika:\n{question}\n\n"
                                f"Dostępne fragmenty dokumentów:\n{context_block}"
                            )
                        }
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 900,
            },
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise LLMClientError("Przekroczono czas oczekiwania na odpowiedź Gemini API.", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise LLMClientError("Nie udało się połączyć z usługą Gemini API.", status_code=502) from exc

        if response.status_code in (401, 403):
            raise LLMClientError("Nieprawidłowy lub nieautoryzowany klucz Gemini API.", status_code=401)
        if response.status_code == 429:
            raise LLMClientError("Przekroczono limit zapytań po stronie Gemini API. Spróbuj za chwilę.", status_code=429)
        if response.status_code >= 400:
            raise LLMClientError(
                f"Gemini API zwróciło błąd (HTTP {response.status_code}).",
                status_code=502,
            )

        try:
            data = response.json()
            candidates = data.get("candidates") or []
            parts = candidates[0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts).strip()
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMClientError("Otrzymano nieoczekiwaną strukturę odpowiedzi z Gemini API.", status_code=502) from exc

        if not text:
            raise LLMClientError("Gemini API zwróciło pustą odpowiedź.", status_code=502)
        return text

    async def _call_openai(
        self,
        question: str,
        context_block: str,
        model: str,
        api_key: str,
    ) -> str:
        url = "https://api.openai.com/v1/chat/completions"
        payload = {
            "model": model,
            "temperature": 0.1,
            "max_tokens": 900,
            "messages": [
                {"role": "system", "content": GROUNDED_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"Pytanie użytkownika:\n{question}\n\n"
                        f"Dostępne fragmenty dokumentów:\n{context_block}"
                    ),
                },
            ],
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise LLMClientError("Przekroczono czas oczekiwania na odpowiedź OpenAI API.", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise LLMClientError("Nie udało się połączyć z usługą OpenAI API.", status_code=502) from exc

        if response.status_code in (401, 403):
            raise LLMClientError("Nieprawidłowy lub nieautoryzowany klucz OpenAI API.", status_code=401)
        if response.status_code == 429:
            raise LLMClientError("Przekroczono limit zapytań po stronie OpenAI API. Spróbuj za chwilę.", status_code=429)
        if response.status_code >= 400:
            raise LLMClientError(
                f"OpenAI API zwróciło błąd (HTTP {response.status_code}).",
                status_code=502,
            )

        try:
            data = response.json()
            text = data["choices"][0]["message"]["content"].strip()
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMClientError("Otrzymano nieoczekiwaną strukturę odpowiedzi z OpenAI API.", status_code=502) from exc

        if not text:
            raise LLMClientError("OpenAI API zwróciło pustą odpowiedź.", status_code=502)
        return text

    async def generate_answer(
        self,
        question: str,
        hits: list[RetrievedChunk],
        override_provider: Optional[str] = None,
        override_api_key: Optional[str] = None,
    ) -> GenerationResult:
        """Generate a grounded answer from retrieved chunks using the resolved provider."""
        provider, model_name, api_key = self.resolve_provider(
            override_provider=override_provider,
            override_api_key=override_api_key,
        )

        if not hits:
            return GenerationResult(
                answer=NOT_FOUND_ANSWER_PL,
                found_in_documents=False,
                mode=provider,
                model_used=model_name,
            )

        if provider == "demo":
            answer = self._synthesize_demo_answer(question, hits)
            return GenerationResult(
                answer=answer,
                found_in_documents=True,
                mode="demo",
                model_used=model_name,
            )

        context_block = self._build_context_block(hits)
        if provider == "gemini":
            raw_answer = await self._call_gemini(question, context_block, model_name, api_key)
        else:
            raw_answer = await self._call_openai(question, context_block, model_name, api_key)

        if NOT_FOUND_SENTINEL in raw_answer:
            cleaned = raw_answer.replace(NOT_FOUND_SENTINEL, "").lstrip(" :—-\n").strip()
            return GenerationResult(
                answer=cleaned or NOT_FOUND_ANSWER_PL,
                found_in_documents=False,
                mode=provider,
                model_used=model_name,
            )

        return GenerationResult(
            answer=raw_answer,
            found_in_documents=True,
            mode=provider,
            model_used=model_name,
        )
