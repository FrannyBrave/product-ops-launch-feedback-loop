# Single-container production build: React frontend + FastAPI backend + DuckDB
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
    COOKIE_SECURE=true

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ ./backend/
COPY config/ ./config/
COPY data/ ./data/
COPY sql/ ./sql/
COPY evals/ ./evals/
COPY workflows/ ./workflows/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

RUN python data/generate_synthetic_data.py

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
