# Cloud Run image for the LexGuard FastAPI backend.
#
# Pin Python 3.11 here (local dev is 3.10; prod is the version that matters).
# The slim image keeps cold-start small. uvicorn binds to $PORT (Cloud Run
# injects 8080 by default).

FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install deps first so the layer is cached when only app code changes.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# App code.
COPY app ./app

# Cloud Run sets PORT; default to 8080 for local `docker run` testing.
ENV PORT=8080
EXPOSE 8080

# `exec` so signals reach uvicorn cleanly. Workers=1 — Cloud Run scales by
# starting new container instances, not by adding workers inside one.
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1
