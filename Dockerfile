# Single-image deploy: builds the React frontend, then bundles it into the
# FastAPI image so one Cloud Run service serves both UI and API at the same
# origin (no CORS, one URL).
#
# Build from the project ROOT:
#   gcloud run deploy lexguard --source . --region us-central1 ...

# ---------- Stage 1: build the frontend ----------
FROM node:22-alpine AS frontend-build

WORKDIR /app/frontend

# Install with the lockfile for reproducible builds.
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund

# Copy the rest and produce /app/frontend/dist
COPY frontend/ ./
RUN npm run build


# ---------- Stage 2: backend + static ----------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Backend deps first so the layer caches when only app code changes.
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Backend code at /app/app/  (so `uvicorn app.main:app` resolves).
COPY backend/app ./app

# Built frontend at /app/static/  (main.py mounts this if present).
COPY --from=frontend-build /app/frontend/dist ./static

ENV PORT=8080
EXPOSE 8080

CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1
