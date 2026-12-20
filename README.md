# Asystent AI do przeszukiwania dokumentacji i plików PDF (RAG)

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?style=flat-square&logo=fastapi&logoColor=white)
![RAG](https://img.shields.io/badge/RAG-BM25%20%2B%20TF--IDF-6366F1?style=flat-square)
![Docker](https://img.shields.io/badge/Docker-Non--Root-2496ED?style=flat-square&logo=docker&logoColor=white)
![LiveDemo](https://img.shields.io/badge/LiveDemo-GitHub%20Pages-0EA5E9?style=flat-square&logo=githubpages&logoColor=white)
![Version](https://img.shields.io/badge/Wersja-1.3.0-8B5CF6?style=flat-square)
![License](https://img.shields.io/badge/Licencja-MIT-10B981?style=flat-square)

Aplikacja webowa klasy **RAG (Retrieval-Augmented Generation)** zbudowana w **Pythonie (FastAPI)**, która umożliwia przesyłanie firmowych plików PDF (cenników, regulaminów, procedur, dokumentacji technicznej) i zadawanie pytań w języku naturalnym. System zwraca **odpowiedzi osadzone wyłącznie w źródłach**, wskazując **dokładną nazwę dokumentu, numer strony oraz cytowany fragment tekstu**, a wbudowany **rate limiter per-IP** chroni zasoby oraz budżet API.

> **Interaktywne LiveDemo (GitHub Pages — 0 zł, bez cold startu, bez serwera na własnym PC):**
> **[https://keslid.github.io/rag-pdf-assistant/](https://keslid.github.io/rag-pdf-assistant/)**
>
> Interfejs automatycznie wykrywa środowisko: na GitHub Pages działa w trybie przeglądarkowym z pełnym wyszukiwaniem BM25/TF-IDF, cytowaniami stron i symulacją Rate Limitu (`429`), a przy wdrożeniu kontenera Docker (Hugging Face Spaces / Render) łączy się bezpośrednio z produkcyjnym backendem **FastAPI** (z obsługą Gemini API / OpenAI API).
>
> Zobacz pełny poradnik wdrożenia w chmurze: **[docs/LIVE_DEMO_GUIDE.md](docs/LIVE_DEMO_GUIDE.md)**.

---

## Kluczowe funkcje

- **Q&A dla plików PDF (przetwarzanie strona po stronie):** ekstrakcja tekstu z użyciem `pypdf` z zachowaniem dokładnych numerów stron (`1-indexed`) i podziałem na nakładające się fragmenty (chunking z overlapem).
- **Dokładne cytowania źródeł i numerów stron:** każda odpowiedź zawiera listę źródeł (`[Dokument, str. X]`), współczynnik dopasowania oraz rozwijany cytat z oryginalnego dokumentu. Brak pasujących informacji skutkuje jawnym komunikatem (`found_in_documents: false`) zamiast halucynacji.
- **Analiza i streszczenie PDF (`GET /api/documents/{doc_id}/summary`, v1.3.0):** 1-kliknięciowy przycisk *Podsumuj* przy każdym dokumencie otwiera streszczenie z liczbą słów, szacowanym czasem czytania, najważniejszymi punktami wg stron, automatyczną ekstrakcją faktów (`kwota`, `procent`, `termin`, `kontakt`, `standard`) podlinkowanych do **Page Inspectora** oraz 3 proponowanymi pytaniami startowymi.
- **Tryb porównania dokumentów (`POST /api/compare`, v1.3.0):** przełącznik *Zapytaj AI* / *Porównaj dokumenty* pozwala zadać jedno pytanie równolegle przez wiele plików PDF i obejrzeć porównanie wyników obok siebie (status dopasowania, pewność `%`, streszczenie, klikalne cytaty stron, kopiowanie porównania oraz zapis w raporcie Markdown `.md`).
- **Wyszukiwanie pełnotekstowe fraz + skrót `Ctrl+K` (`POST /api/search`, v1.2.0 / v1.3.0):** błyskawiczne wyszukiwanie fraz w panelu bocznym (*Szukaj w dokumentach*, wywoływane skrótem `Ctrl+K` / `Cmd+K`, odporne na polskie znaki diakrytyczne i wielkość liter) z kontekstowym wycinkiem, bezpiecznym podświetleniem (`<mark>`) i 1-kliknięciowym przejściem do wskazanej strony w **Page Inspectorze**.
- **Wskaźnik pewności odpowiedzi i inteligentne pytania uzupełniające (v1.2.0):** każda odpowiedź zwraca skalibrowany wskaźnik pewności (`confidence_score` / `confidence_level`: wysoka / średnia / niska) oraz 2–3 klikalne pytania uzupełniające (*Zapytaj dalej*, `suggested_followups`) osadzone w cytowanych dokumentach.
- **Panel Statystyk RAG na żywo (`GET /api/analytics`, v1.2.0):** modal *Statystyki* prezentuje w czasie rzeczywistym kluczowe KPI (liczba zapytań AI, skuteczność źródeł `%`, średni czas odpowiedzi `ms`, blokady limitu `429`, wyszukiwania fraz) oraz ranking najczęściej cytowanych dokumentów — wyłącznie w pamięci, bez logowania PII, treści pytań ani kluczy API.
- **Podgląd pełnej strony źródłowej (`Page Inspector`, v1.1.0):** jednym kliknięciem (*Podgląd strony X* na karcie źródła lub *Podgląd* w panelu dokumentów) otworzysz pełną treść strony PDF z nawigacją *Poprzednia / Następna* oraz bezpiecznym podświetleniem dopasowanych terminów (`<mark>` bez `innerHTML`).
- **Eksport sesji Q&A do Markdown (`.md`) i kopiowanie z cytatami (v1.1.0):** przycisk *Kopiuj z cytatami* przy każdej odpowiedzi AI oraz przycisk *Eksportuj (.md)* generujący gotowy raport sesji (`raport-rag-YYYY-MM-DD.md`) z pełnymi źródłami.
- **Metryki wykonania RAG i Dark Mode (v1.1.0):** każda odpowiedź zwraca czas wykonania (`latency_ms`) i liczbę przeszukanych fragmentów (`searched_chunks`), a nagłówek zawiera przełącznik motywu **Jasny / Ciemny** respektujący `prefers-color-scheme: dark`.
- **Lekki, hybrydowy retriever BM25 + TF-IDF:** w pełni pythonowy silnik wyszukiwania z normalizacją polskich znaków diakrytycznych i obsługą odmian — bez ciężkich zależności typu PyTorch/FAISS, dzięki czemu aplikacja startuje w sekundy nawet na darmowych planach chmurowych.
- **Rate Limiting per-IP (`HTTP 429` + nagłówki):** bezpieczny wątkowo mechanizm przesuwnego okna (limit minutowy i dzienny) obsługujący `X-Forwarded-For` za reverse proxy. Zwraca nagłówki `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` oraz `Retry-After` wraz z licznikiem odliczania w interfejsie.
- **Tryb Demo + Gemini API + OpenAI API + BYOK:**
  - **Tryb Demo (`LLM_PROVIDER=demo`):** działa natychmiast, bez klucza API i bez żadnych kosztów — generuje przejrzystą syntezę ekstrakcyjną na podstawie znalezionych fragmentów z cytowaniami.
  - **Gemini API / OpenAI API:** generowanie odpowiedzi przez `httpx` (async) ze ścisłym promptem uziemiającym (grounded prompt).
  - **BYOK (Bring Your Own Key):** opcjonalne podanie własnego klucza w sesji przeglądarki (`X-LLM-Provider`, `X-API-Key`) bez zapisywania po stronie serwera.
- **Gotowe przykładowe dokumenty na start (3 PDF-y, łącznie 10 stron):** przy pierwszym uruchomieniu (`AUTO_LOAD_SAMPLES=true`) ładowane są trzy polskie dokumenty biznesowe z `sample_docs/`:
  - `Cennik_Uslug_IT_2026.pdf` (3 strony — pakiety Starter/Business/Enterprise, SLA, rabat 15%, migracja do chmury, warunki płatności),
  - `Regulamin_i_Procedury_Firmowe.pdf` (4 strony — praca zdalna, zgłaszanie incydentów bezpieczeństwa, fakturowanie, godziny wsparcia, onboarding),
  - `Polityka_Bezpieczenstwa_i_RODO_2026.pdf` (3 strony — zasady RODO, kontakt do IOD, retencja 5 lat, szyfrowanie AES-256 / TLS 1.3, MFA/2FA, backupy co 6 h w dwóch regionach UE, zgłaszanie naruszeń do UODO w 72 h, audyty i realizacja praw podmiotów danych w 14 dni).

---

## Architektura systemu

```mermaid
flowchart LR
    U["Użytkownik / Przeglądarka"] -->|"POST /api/documents/upload"| V["Walidacja PDF (.pdf, %PDF-, rozmiar)"]
    V --> P["Ekstrakcja strona po stronie (pypdf)"]
    P --> C["Chunking z overlapem + numer strony"]
    C --> S["Indeks dokumentów (pamięć + JSON)"]

    U -->|"POST /api/ask"| RL["Rate Limiter per-IP (okno min/dzień)"]
    RL -->|"Limit przekroczony"| E429["HTTP 429 + Retry-After"]
    RL -->|"OK + X-RateLimit-*"| R["Hybrydowy Retriever (BM25 + TF-IDF)"]
    S --> R
    R -->|"Top-K fragmentów + strony"| G["Generator odpowiedzi (Tryb Demo / Gemini / OpenAI)"]
    G -->|"Odpowiedź + cytowania [Dokument, str. X]"| U
```

---

## Endpointy REST API

| Metoda | Ścieżka | Opis | Kody statusu |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Interfejs webowy aplikacji (`static/index.html`) | `200` |
| `GET` | `/api/health` | Lekki healthcheck dla chmury (`status`, `mode`, `documents_count`, `version: "1.3.0"`) | `200` |
| `GET` | `/api/status` | Aktywny tryb LLM, model, statystyki bazy dokumentów i stan limitu zapytań | `200` |
| `GET` | `/api/documents` | Lista wszystkich zaindeksowanych dokumentów PDF wraz z liczbą stron i chunków | `200` |
| `GET` | `/api/documents/{doc_id}/pages/{page_number}` | Pełna treść wskazanej strony PDF dla Page Inspectora (`document_id`, `filename`, `page_number`, `total_pages`, `text`) | `200`, `404` |
| `GET` | `/api/documents/{doc_id}/summary` | Strukturalne streszczenie dokumentu PDF (`word_count`, `estimated_read_minutes`, `key_highlights`, `extracted_facts`, `suggested_questions`) | `200`, `404` |
| `POST` | `/api/documents/upload` | Upload i indeksacja pliku PDF (`multipart/form-data`, pole `file`) | `201`, `400`, `413`, `429` |
| `POST` | `/api/documents/load-samples` | Załadowanie przykładowych plików PDF z katalogu `sample_docs/` | `200` |
| `DELETE` | `/api/documents/{doc_id}` | Usunięcie wybranego dokumentu z indeksu | `200`, `404` |
| `POST` | `/api/ask` | Zadanie pytania (`question`, `document_ids`, `top_k`) — odpowiedź, cytowania, pewność (`confidence_score`/`confidence_level`), `suggested_followups` oraz metryki (`latency_ms`, `searched_chunks`) | `200`, `422`, `429`, `502` |
| `POST` | `/api/compare` | Porównanie wielu dokumentów dla jednego pytania (`question`, `document_ids`, `top_k_per_doc`) — osobne wyniki, pewność, cytowania oraz nagłówki `X-RateLimit-*` | `200`, `422`, `429` |
| `POST` | `/api/search` | Wyszukiwanie pełnotekstowe fraz (`query`, `document_ids`, `limit`, odporne na polskie znaki) zwracające trafienia per strona ze `snippet` i `match_count` | `200`, `422` |
| `GET` | `/api/analytics` | Statystyki sesji RAG na żywo (`total_queries`, `grounding_rate_pct`, `avg_latency_ms`, `rate_limited_requests`, `search_queries`, `top_cited_documents`; bez PII) | `200` |

### Przykładowe zapytanie `POST /api/ask`

```json
{
  "question": "Ile kosztuje pakiet Enterprise i jaki ma czas reakcji SLA?",
  "document_ids": null,
  "top_k": 4
}
```

Nagłówki zwracane przez `/api/ask`:
- `X-RateLimit-Limit` — limit zapytań w oknie minutowym
- `X-RateLimit-Remaining` — pozostała liczba zapytań w bieżącym oknie
- `X-RateLimit-Reset` — liczba sekund do odnowienia limitu
- `Retry-After` — zwracany przy `HTTP 429 Too Many Requests`

---

## Bezpieczeństwo i prywatność


- **Klucze BYOK bez zapisu na serwerze:** klucze przekazywane przez użytkownika w interfejsie (`X-LLM-Provider`, `X-API-Key`) są używane wyłącznie w pamięci dla pojedynczego żądania — nigdy nie trafiają na dysk ani do logów.
- **Ochrona budżetu API (Rate Limiting):** niezależne limity minutowe i dzienne per-IP zapobiegają nadużyciom i niespodziewanym kosztom przy podłączeniu zewnętrznego API LLM.
- **Wielowarstwowa walidacja uploadu PDF:** sprawdzane są rozszerzenie `.pdf`, nagłówek binarny (magic bytes `%PDF-`), limit rozmiaru (`MAX_UPLOAD_MB`) oraz poprawność parsowania tekstu.
- **Ochrona przed XSS w interfejsie:** wszystkie dane z nazw plików, fragmentów PDF i odpowiedzi modelu są bezpiecznie escapowane (`textContent` / sanitizacja HTML) bez surowego wstrzykiwania `innerHTML`.
- **Kontener bez uprawnień roota:** `Dockerfile` uruchamia proces aplikacji jako nieuprzywilejowany użytkownik `appuser` (UID `1000`).

---

## Struktura projektu

```text
rag-pdf-assistant/
├── app/
│   ├── config.py           # Konfiguracja ze zmiennych środowiskowych
│   ├── models.py           # Kontrakt API (Pydantic v2)
│   ├── pdf_processor.py    # Ekstrakcja PDF strona po stronie i chunking
│   ├── rag_engine.py       # Hybrydowy retriever BM25 + TF-IDF (PL-friendly)
│   ├── llm_client.py       # Tryb Demo + integracja Gemini / OpenAI (httpx)
│   ├── rate_limiter.py     # Sliding-window rate limiter per-IP
│   ├── analytics.py        # Wątkowo bezpieczne statystyki sesji RAG w pamięci (bez PII)
│   ├── storage.py          # Indeks w pamięci + persystencja JSON + sample docs
│   └── main.py             # Aplikacja FastAPI i endpointy REST
├── static/
│   ├── index.html          # Interfejs webowy (PL)
│   ├── styles.css          # Nowoczesny, responsywny styl UI
│   ├── demo_adapter.js     # Adapter przeglądarkowy dla GitHub Pages LiveDemo
│   └── app.js              # Logika frontendu (vanilla JS, XSS-safe)
├── sample_docs/
│   ├── Cennik_Uslug_IT_2026.pdf
│   ├── Regulamin_i_Procedury_Firmowe.pdf
│   └── Polityka_Bezpieczenstwa_i_RODO_2026.pdf
├── scripts/
│   └── generate_sample_pdfs.py
├── tests/                  # Testy jednostkowe i integracyjne (pytest + TestClient)
├── docs/
│   └── LIVE_DEMO_GUIDE.md  # Poradnik darmowego wdrożenia LiveDemo w chmurze
├── Dockerfile              # Obraz produkcyjny (Python 3.11-slim, non-root)
├── render.yaml             # Render Blueprint (wdrożenie 1-click z GitHuba)
├── .env.example            # Szablon zmiennych środowiskowych
└── requirements.txt
```

---

## Uruchomienie lokalne (wyłącznie na `127.0.0.1`)

> Aplikację lokalną należy uruchamiać z wiązaniem wyłącznie do pętli zwrotnej `127.0.0.1`, dzięki czemu nie jest dostępna z zewnątrz ani z sieci lokalnej.

```bash
# 1. Utwórz i aktywuj środowisko wirtualne
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

# 2. Zainstaluj zależności
pip install -r requirements.txt

# 3. (Opcjonalnie) Skopiuj konfigurację środowiskową
cp .env.example .env

# 4. Uruchom aplikację ręcznie wyłącznie lokalnie (127.0.0.1)
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Po ręcznym uruchomieniu aplikacja jest dostępna wyłącznie na Twoim komputerze pod adresem `http://127.0.0.1:8000` (dokumentacja Swagger UI: `http://127.0.0.1:8000/docs`).

### Uruchomienie testów automatycznych (in-process, bez otwierania portów)

```bash
pytest -v
```

---

## Zmienne środowiskowe

Pełny szablon znajduje się w pliku [`.env.example`](.env.example).

| Zmienna | Domyślna wartość | Opis |
| :--- | :--- | :--- |
| `LLM_PROVIDER` | `demo` | Dostawca odpowiedzi: `demo`, `gemini` lub `openai` |
| `GEMINI_API_KEY` | *(puste)* | Klucz Google Gemini API (opcjonalny) |
| `OPENAI_API_KEY` | *(puste)* | Klucz OpenAI API (opcjonalny) |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Model Gemini używany przy `LLM_PROVIDER=gemini` |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model OpenAI używany przy `LLM_PROVIDER=openai` |
| `RATE_LIMIT_PER_MINUTE` | `10` | Limit zapytań na minutę dla jednego adresu IP |
| `RATE_LIMIT_PER_DAY` | `100` | Limit zapytań na dobę dla jednego adresu IP |
| `MAX_UPLOAD_MB` | `10` | Maksymalny rozmiar pojedynczego pliku PDF (MB) |
| `DATA_DIR` | `data` | Katalog zapisu roboczego indeksu JSON |
| `AUTO_LOAD_SAMPLES` | `true` | Automatyczne załadowanie plików z `sample_docs/` przy pustej bazie |

---

## Publiczne LiveDemo w chmurze (0 zł)

Projekt wspiera **dwa bezkosztowe, w 100% odizolowane od Twojego komputera warianty LiveDemo**:

1. **Natychmiastowe LiveDemo na GitHub Pages (0 cold startu):**
   - **[https://keslid.github.io/rag-pdf-assistant/](https://keslid.github.io/rag-pdf-assistant/)**
   - Publikowane bezpośrednio z gałęzi `gh-pages` (statyczny build katalogu `static/` z adapterem `demo_adapter.js`).
2. **Pełny backend FastAPI w kontenerze Docker (Hugging Face Spaces / Render.com):**
   - Gotowy `Dockerfile` (port `7860`, `${PORT:-7860}`, non-root `appuser`) oraz `render.yaml` umożliwiają uruchomienie pełnego backendu Python + `pypdf` + opcjonalne Gemini/OpenAI API.

Szczegółowa instrukcja wdrożenia wszystkich opcji:
👉 **[docs/LIVE_DEMO_GUIDE.md](docs/LIVE_DEMO_GUIDE.md)**
