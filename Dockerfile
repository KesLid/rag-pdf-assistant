# Produkcyjny obraz Docker dla Asystenta RAG PDF (FastAPI)
# Kompatybilny z Hugging Face Spaces (Docker, port 7860), Render, Railway i Fly.io
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860

# Utworzenie nieuprzywilejowanego użytkownika (UID 1000 - kompatybilny z HF Spaces)
RUN useradd --create-home --uid 1000 --shell /bin/bash appuser

WORKDIR /app

# Instalacja zależności Pythona z wykorzystaniem cache warstw Dockera
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Kopiowanie kodu aplikacji, zasobów statycznych i przykładowych dokumentów PDF
COPY --chown=appuser:appuser app/ ./app/
COPY --chown=appuser:appuser static/ ./static/
COPY --chown=appuser:appuser sample_docs/ ./sample_docs/

# Katalog roboczy na indeks dokumentów z uprawnieniami dla appuser
RUN mkdir -p /app/data && chown -R appuser:appuser /app/data

USER appuser

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"7860\")}/api/health', timeout=3)" || exit 1

# Dynamiczny port (${PORT:-7860}) zapewnia zgodność z Render, HF Spaces, Railway i Fly.io
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
