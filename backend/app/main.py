"""
FastAPI entrypoint for LexGuard.

Step 3: /analyze runs real Gemini Flash clause extraction when GEMINI_API_KEY
is set. Falls back to the step-2 fixture otherwise so frontend dev keeps
working without an API key. Per-IP rate limiting is on by default.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .extraction import extract_clauses
from .llm import LLMError, is_configured
from .rate_limit import per_ip_rate_limit
from .schemas import AnalyzeResponse

logger = logging.getLogger("lexguard")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

settings = get_settings()

app = FastAPI(
    title="LexGuard API",
    version="0.3.0",
    description="AI contract intelligence — step 5 (adversarial multi-agent reasoning).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, object]:
    return {
        "status": "ok",
        "stage": "step-5-adversarial-agents",
        "gemini_configured": is_configured(),
        "rate_limit_per_min": settings.analyze_rate_per_min,
    }


@app.post(
    "/analyze",
    response_model=AnalyzeResponse,
    dependencies=[Depends(per_ip_rate_limit)],
)
async def analyze(file: UploadFile = File(...)) -> AnalyzeResponse:
    """Accept an uploaded contract and return extracted clauses.

    The file is read into memory and discarded after the request. SHA-256 is
    logged for traceability; raw clause text is never logged.
    """
    raw = await file.read()
    if len(raw) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file.",
        )
    if len(raw) > settings.max_pdf_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.max_pdf_bytes} bytes.",
        )

    try:
        response = await extract_clauses(filename=file.filename or "uploaded.pdf", raw_bytes=raw)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except LLMError as e:
        logger.exception("Gemini extraction failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Upstream LLM error: {e}",
        ) from e

    logger.info(
        "analyze hash=%s filename=%s clauses=%d severity=%s",
        response.document.sha256[:12],
        response.document.filename,
        len(response.clauses),
        response.overall_severity.value,
    )
    return response


# ---------------------------------------------------------------------------
# Serve the built frontend from the same Cloud Run service (single deploy).
# /static/ exists only inside the production image — locally we run Vite
# separately on :5173, so the mount is skipped if the dir is missing.
# Mount LAST so /health and /analyze take precedence over the catch-all.
# ---------------------------------------------------------------------------
_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if _STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(_STATIC_DIR), html=True), name="static")
    logger.info("Serving static frontend from %s", _STATIC_DIR)
else:
    logger.info("No %s — running in API-only mode (frontend dev server expected on :5173)", _STATIC_DIR)
