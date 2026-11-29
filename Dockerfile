# GrowthPilot AI — Production Multi-Stage Docker Image (Render Free Web Service Compatible)
# Security: Public demo lock enabled by default; live Claude & BigQuery SDKs/credentials excluded.

FROM node:22-slim AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PUBLIC_DEMO_LOCK=true \
    DEMO_MODE=replay \
    ALLOW_LIVE_AI=false \
    ANALYTICS_BACKEND=duckdb \
    COOKIE_SECURE=true \
    PORT=8000

COPY backend/requirements-prod.txt ./backend/requirements-prod.txt
RUN pip install --no-cache-dir -r backend/requirements-prod.txt

COPY backend/ ./backend/
COPY config/ ./config/
COPY data/generate_synthetic_data.py ./data/generate_synthetic_data.py
COPY data/meridian/ ./data/meridian/
COPY data/bigquery_snapshots/ ./data/bigquery_snapshots/
COPY data/recorded_traces/ ./data/recorded_traces/
COPY data/sql_change_register.json ./data/sql_change_register.json
COPY data/bigquery_revalidation/ ./data/bigquery_revalidation/
COPY sql/ ./sql/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Build read-only DuckDB analytical database reproducibly from versioned synthetic CSVs
RUN python -c "from data.generate_synthetic_data import build_duckdb; build_duckdb()" && \
    chmod 444 data/meridian/meridian.duckdb && \
    useradd -m -u 10001 appuser && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/api/health', timeout=3)"

# Single worker stays well within Render Free 512 MB RAM and preserves in-process visitor session store
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --limit-concurrency 64"]
