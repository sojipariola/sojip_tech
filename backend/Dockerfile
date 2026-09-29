# Production backend image. (Development uses Dockerfile.dev: root, --reload,
# source bind-mounted.) Build:  docker build -t sojip-backend ./backend
FROM python:3.11-slim

# pandoc + XeLaTeX: the markdown -> PDF pipeline (app/services/pdf_service.py,
# teacher-note and dossier PDFs). ~350MB, but real typesetting; no compiler
# is needed because every Python dependency ships a binary wheel.
RUN apt-get update && apt-get install -y --no-install-recommends \
      curl pandoc texlive-xetex texlive-latex-base texlive-fonts-recommended \
      lmodern fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Never run as root inside the container.
RUN useradd --create-home --uid 10001 app
WORKDIR /app

# requirements.txt also lists test/lint tools (pytest, ruff…). They have no
# business in a production image, so drop them here rather than maintaining
# a second, drift-prone list.
COPY requirements.txt .
RUN grep -v -E '^(pytest|pytest-asyncio|pytest-cov|ruff)([=<>[ ]|$)' requirements.txt > requirements.prod.txt \
    && pip install --no-cache-dir -r requirements.prod.txt

COPY --chown=app:app . .

# Uploaded avatars live here; mount a named volume at /app/media so they
# survive redeploys. Created and owned by `app` so the volume inherits it.
RUN mkdir -p /app/media && chown app:app /app/media

USER app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4).status == 200 else 1)"

# Two workers: sign-in throttling and everything else keep their state in
# Redis/Postgres, not in-process, so workers are interchangeable.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
