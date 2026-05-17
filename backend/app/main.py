"""
FastAPI entrypoint for LexGuard.

Step 1: /analyze accepts a PDF (or any file — content is ignored) and returns
a hardcoded AnalyzeResponse. In step 3 this becomes a real Gemini pipeline.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, File, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .fixtures import sample_response
from .schemas import AnalyzeResponse

logger = logging.getLogger("lexguard")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

settings = get_settings()

app = FastAPI(
    title="LexGuard API",
    version="0.1.0",
    description="AI contract intelligence — step 1 scaffold.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "stage": "step-1-scaffold"}


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(file: UploadFile = File(...)) -> AnalyzeResponse:
    """Accept an uploaded contract and return a (currently hardcoded) analysis.

    The file is read into memory, hashed, and discarded — nothing is persisted
    to disk. Real Gemini-driven extraction lands in step 3.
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

    response = sample_response(filename=file.filename or "uploaded.pdf", raw_bytes=raw)
    logger.info(
        "analyze hash=%s filename=%s clauses=%d severity=%s",
        response.document.sha256[:12],
        response.document.filename,
        len(response.clauses),
        response.overall_severity.value,
    )
    return response
