# Poradnik wdrożenia publicznego LiveDemo w chmurze (bez używania własnego komputera jako serwera)

Ten poradnik prowadzi krok po kroku przez publikację projektu **Asystent AI do przeszukiwania dokumentacji i plików PDF (RAG)** na GitHubie oraz uruchomienie darmowego, publicznego adresu **HTTPS LiveDemo**, który możesz bezpiecznie umieścić w CV i na LinkedIn.

---

## Dlaczego wdrożenie w chmurze jest w 100% odizolowane od Twojego komputera?

Jeśli nie chcesz wystawiać własnego komputera do internetu — **to bardzo dobra decyzja**. Wdrożenie na Hugging Face Spaces lub Render.com działa w następujący sposób:

1. **Zero otwartych portów w domu:** nie instalujesz tuneli (typu ngrok), nie przekierowujesz portów na routerze i nie uruchamiasz żadnego serwera na swoim PC.
2. **Pełna izolacja sprzętowa i sieciowa:** aplikacja buduje się z pliku `Dockerfile` i uruchamia wyłącznie na serwerach dostawcy chmury, w osobnym kontenerze jako użytkownik bez uprawnień roota (`appuser`).
3. **Działa 24/7 niezależnie od Ciebie:** możesz wyłączyć komputer, a rekruter nadal otworzy Twoje LiveDemo po szyfrowanym połączeniu HTTPS.
4. **Zero wrażliwych plików w repozytorium:** plik `.gitignore` blokuje przypadkowe wysłanie `.env` oraz tymczasowych plików z `data/`, a jednocześnie dołącza przykładowe dokumenty z `sample_docs/*.pdf`, dzięki czemu demo działa od pierwszej sekundy.

---

## Krok 1: Publikacja lokalnego repozytorium na GitHubie

1. Zaloguj się na [github.com](https://github.com) i kliknij **New repository**.
2. Wpisz nazwę, np. `rag-pdf-assistant`, wybierz **Public** i kliknij **Create repository** (nie zaznaczaj opcji dodawania README ani `.gitignore` — projekt już je posiada).
3. W folderze projektu uruchom w terminalu poniższe komendy (podstawiając własny login GitHub):

```bash
# Sprawdź, czy nie ma żadnych niepożądanych plików (np. .env)
git status

# Ustaw gałąź główną i podepnij zdalne repozytorium GitHub
git branch -M main
git remote add origin https://github.com/<TWOJ-LOGIN>/rag-pdf-assistant.git

# Wyślij kod na GitHuba
git push -u origin main
```

Po odświeżeniu strony repozytorium na GitHubie zobaczysz kompletny kod, polskie `README.md` z diagramem architektury oraz gotowe pliki `Dockerfile`, `render.yaml` i `sample_docs/*.pdf`.

---

## Krok 2: Wybierz darmowy hosting LiveDemo

### Opcja 1 (Najszybsza — 0 cold startu): GitHub Pages (`gh-pages`)

Projekt zawiera lekki adapter przeglądarkowy (`static/demo_adapter.js`), dzięki czemu ten sam interfejs działa natychmiast jako publiczne, interaktywne LiveDemo HTTPS na gałęzi `gh-pages` pod adresem:

- **`https://keslid.github.io/rag-pdf-assistant/`** *(lub `https://<TWOJ-LOGIN>.github.io/rag-pdf-assistant/`)*

**Jak działa publikacja na GitHub Pages (`gh-pages`):**
1. Gałąź `gh-pages` zawiera gotowy statyczny build plików z katalogu `static/` (`index.html` ze ścieżkami `./`, `styles.css`, `app.js`, `demo_adapter.js` oraz `.nojekyll`), nie zmieniając katalogu `static/` używanego przez FastAPI na gałęzi `main`.
2. W ustawieniach repozytorium **Settings → Pages** źródło jest ustawione na **Deploy from a branch → `gh-pages` / `/ (root)`**.
3. Po ok. 30 sekundach aplikacja działa pod publicznym adresem HTTPS **bez wybudzania kontenera (0 cold startu)** — z pełnym wyszukiwaniem BM25/TF-IDF po wszystkich 3 przykładowych dokumentach (10 stron, w tym `Polityka_Bezpieczenstwa_i_RODO_2026.pdf`), analizą i streszczeniem PDF (**Podsumuj** z ekstrakcją kluczowych faktów), trybem porównania dokumentów obok siebie (**Porównaj dokumenty**), wyszukiwaniem pełnotekstowym fraz (*Szukaj w dokumentach*, skrót `Ctrl+K`), wskaźnikiem pewności odpowiedzi i klikalnymi pytaniami *Zapytaj dalej*, panelem **Statystyki** RAG na żywo, cytowaniami stron (`Strona X`), podglądem pełnej strony (**Page Inspector** z podświetleniem terminów), eksportem rozmowy do Markdown (`.md`), przełącznikiem **Dark Mode**, metrykami RAG (`latency_ms`, `searched_chunks`), obsługą uploadu PDF w przeglądarce oraz działającym limitem `429 Too Many Requests`.

> **Kiedy wybrać Opcję A (Hugging Face Spaces) lub Opcję B (Render)?**
> Gdy oprócz natychmiastowego LiveDemo na GitHub Pages chcesz udostępnić również **pełny serwerowy backend FastAPI + `pypdf`** z obsługą serwerowych kluczy **Gemini API / OpenAI API** i publicznymi endpointami `/api/docs`.

---

### Opcja A (Pełny backend Docker — bez karty kredytowej): Hugging Face Spaces (Docker)

Hugging Face Spaces oferuje darmowe kontenery Docker (`CPU basic`, 2 vCPU, 16 GB RAM) bez wymagania karty płatniczej. Nasz `Dockerfile` jest od razu skonfigurowany pod wymagany przez HF Spaces port `7860` oraz użytkownika `UID 1000`.

1. Załóż darmowe konto lub zaloguj się na [huggingface.co](https://huggingface.co).
2. Kliknij **+ New** → **Space** (lub wejdź na `huggingface.co/new-space`).
3. Wypełnij formularz:
   - **Space name:** np. `rag-pdf-assistant`
   - **License:** `MIT`
   - **Select the Space SDK:** wybierz **Docker**
   - **Choose a Docker template:** wybierz **Blank**
   - **Space hardware:** `CPU basic · 2 vCPU · 16 GB · FREE`
   - **Visibility:** **Public**
4. Kliknij **Create Space**.
5. Prześlij kod projektu do Space — masz dwie proste drogi:
   - **Droga 1 (przez Git — najszybsza):** dodaj Space jako dodatkowy remote i wypchnij gałąź `main`:
     ```bash
     git remote add hf https://huggingface.co/spaces/<TWOJ-NICK-HF>/rag-pdf-assistant
     git push hf main
     ```
     *(Hugging Face może poprosić o User Access Token z uprawnieniem Write zamiast hasła — wygenerujesz go w Settings → Access Tokens).*
   - **Droga 2 (przez przeglądarkę — bez Git):** w zakładce **Files** w Space kliknij **Add file → Upload files** i wrzuć zawartość projektu (`Dockerfile`, `requirements.txt`, `app/`, `static/`, `sample_docs/`).
6. *(Opcjonalnie — domyślnie nie wymagane)* Jeśli chcesz włączyć model Gemini zamiast bezpłatnego Trybu Demo, przejdź do **Settings → Variables and secrets**:
   - dodaj **Variable:** `LLM_PROVIDER` = `gemini`
   - dodaj **Secret:** `GEMINI_API_KEY` = `<Twój klucz z Google AI Studio>`
7. Poczekaj ok. 1–2 minuty, aż status w górnym pasku zmieni się z `Building` na **Running**.
8. Gotowe! Twoje publiczne, bezpieczne LiveDemo HTTPS działa pod adresem:
   - strona Space: `https://huggingface.co/spaces/<TWOJ-NICK-HF>/rag-pdf-assistant`
   - bezpośredni pełnoekranowy URL aplikacji: `https://<TWOJ-NICK-HF>-rag-pdf-assistant.hf.space`

---

### Opcja B (1-click z GitHuba): Render.com (`render.yaml`)

Projekt zawiera plik `render.yaml` (Render Blueprint), który automatycznie konfiguruje usługę Docker, healthcheck `/api/health` oraz bezpieczne zmienne środowiskowe.

1. Zaloguj się na [render.com](https://render.com) za pomocą konta **GitHub**.
2. Kliknij **New +** → **Blueprint** (możesz też użyć **Web Service** wskazując repozytorium).
3. Wybierz repozytorium `rag-pdf-assistant` z listy i nadaj nazwę wdrożeniu.
4. Render automatycznie wykryje plik `render.yaml` i ustawi:
   - **Runtime:** Docker (`./Dockerfile`)
   - **Plan:** Free
   - **Health Check Path:** `/api/health`
   - **Zmienne środowiskowe:** `LLM_PROVIDER=demo`, `RATE_LIMIT_PER_MINUTE=10`, `RATE_LIMIT_PER_DAY=100`, `AUTO_LOAD_SAMPLES=true`
5. Pola `GEMINI_API_KEY` i `OPENAI_API_KEY` (`sync: false`) możesz **zostawić puste** (aplikacja wystartuje od razu w darmowym Trybie Demo) albo wkleić klucz Gemini.
6. Kliknij **Apply** / **Deploy Blueprint**.
7. Po ok. 2–3 minutach Render wygeneruje darmowy publiczny adres HTTPS w formacie:
   `https://rag-pdf-assistant.onrender.com`

> **Wskazówka dotycząca darmowego planu Render:** po 15 minutach braku ruchu darmowa instancja przechodzi w stan uśpienia, więc pierwsze otwarcie linku może potrwać ok. 30–50 sekund (cold start). W Hugging Face Spaces czas wybudzania jest zazwyczaj krótszy.

---

## Krok 3: Tryb Demo (0 zł, zero ryzyka) vs Gemini API Free Tier

Masz pełną kontrolę nad kosztami i bezpieczeństwem:

| Opcja | Koszt | Klucz API | Jak działa |
| :--- | :--- | :--- | :--- |
| **`LLM_PROVIDER=demo`** *(domyślna)* | **0 zł zawsze** | Nie wymagany | Wyszukuje najtrafniejsze fragmenty (BM25 + TF-IDF) i buduje ustrukturyzowaną odpowiedź po polsku z dokładnymi cytowaniami `[Dokument, str. X]`. Zero ryzyka limitów i opłat. |
| **`LLM_PROVIDER=gemini`** *(Free Tier)* | **0 zł w ramach darmowego limitu Google AI Studio** | `GEMINI_API_KEY` jako Secret w chmurze | Generuje naturalne odpowiedzi modelem `gemini-2.0-flash` na podstawie znalezionych fragmentów. Klucz z Google AI Studio (bez podpiętej karty billingowej) nie generuje opłat po wyczerpaniu darmowego limitu. |
| **Tryb BYOK w interfejsie UI** | **0 zł dla Ciebie** | Podaje odwiedzający w przeglądarce | Rekruter może wpisać własny klucz Gemini/OpenAI w panelu *Ustawienia zaawansowane*. Klucz działa tylko w bieżącej sesji i nigdy nie jest zapisywany na serwerze. |

### Jak bezpiecznie włączyć Gemini API Free Tier?

1. Wejdź na [aistudio.google.com/apikey](https://aistudio.google.com/apikey) i wygeneruj darmowy klucz API (bez podpinania płatnego konta billingowego).
2. W panelu chmury (**HF Spaces → Settings → Variables and secrets** lub **Render → Environment**):
   - ustaw zmienną `LLM_PROVIDER=gemini`
   - dodaj **Secret** `GEMINI_API_KEY=<twój-klucz>`
   - zachowaj wbudowane limity `RATE_LIMIT_PER_MINUTE=10` oraz `RATE_LIMIT_PER_DAY=100` (chronią Twój limit API przed automatycznymi botami i wielokrotnym odświeżaniem).
3. **Nigdy** nie wpisuj klucza bezpośrednio w kodzie, `render.yaml`, `Dockerfile` ani nie commituj pliku `.env`.

---

## Checklista przed wklejeniem linku do CV

- [ ] Repozytorium GitHub jest ustawione jako **Public** i wyświetla `README.md` z diagramem architektury.
- [ ] Link do publicznego LiveDemo otwiera się poprawnie w oknie incognito i ładuje 3 przykładowe pliki PDF (`Cennik_Uslug_IT_2026.pdf`, `Regulamin_i_Procedury_Firmowe.pdf`, `Polityka_Bezpieczenstwa_i_RODO_2026.pdf` — łącznie 10 stron).
- [ ] Kliknięcie przykładowego pytania zwraca odpowiedź z kartami źródeł, wskaźnikiem pewności, klikalnymi pytaniami **Zapytaj dalej**, metrykami (`latency_ms`, `searched_chunks`), podglądem pełnej strony (**Podgląd strony X**) oraz działającym przyciskiem **Eksportuj (.md)**.
- [ ] Wyszukiwanie fraz w panelu bocznym (**Szukaj w dokumentach**, skrót `Ctrl+K`) otwiera trafienia w Page Inspectorze, a przycisk **Statystyki** w nagłówku wyświetla statystyki sesji RAG na żywo.
- [ ] Przycisk **Podsumuj** przy dokumencie pokazuje streszczenie i wyekstrahowane fakty z numerami stron, a tryb **Porównaj dokumenty** zestawia odpowiedzi z wielu plików PDF obok siebie.
- [ ] W nagłówku widoczny jest aktywny licznik Rate Limitu (np. `10/10 na min.`).
- [ ] Link do LiveDemo został dodany w sekcji **About / Website** repozytorium na GitHubie oraz w CV obok linku do repozytorium.
