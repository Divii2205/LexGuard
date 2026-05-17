"""
Step 3 — clause extraction pipeline.

    PDF bytes  ──▶  pypdf text per page
                       │
                       ▼
              paginated string with [Page N] markers
                       │
                       ▼
              Gemini 2.0 Flash (response_schema = _ExtractionResult)
                       │
                       ▼
              server-side provenance: locate the model's `quote` inside
              the actual page text, fill char_start/char_end. If the quote
              cannot be found, the clause is REJECTED (anti-hallucination).
                       │
                       ▼
              AnalyzeResponse with clauses (risks=[] — risks come in step 5)
"""

from __future__ import annotations

import hashlib
import io
import logging
from typing import Iterable

from pydantic import BaseModel, Field
from pypdf import PdfReader

from .agents import analyze_clauses, overall_severity_of
from .config import get_settings
from .fixtures import sample_response
from .llm import LLMError, LLMNotConfigured, generate_structured, is_configured
from .prompts import EXTRACTION_SYSTEM_INSTRUCTION, build_extraction_user_prompt
from .schemas import (
    AnalyzeResponse,
    Clause,
    ClauseType,
    DocumentMeta,
    SeverityLevel,
    SourceCitation,
)

logger = logging.getLogger("lexguard.extraction")


# --------------------------------------------------------------------------- #
# Internal schema the LLM is asked to produce. Lean on purpose: char offsets
# are filled server-side from the verbatim `quote`, so Gemini can't fabricate
# them. Defined here (not in schemas.py) because nothing outside this module
# needs to know they exist.
# --------------------------------------------------------------------------- #


# NOTE: do NOT set `extra="forbid"` on schemas passed to Gemini.
# google-genai serializes that as `additionalProperties: false`, which
# Gemini's generation_config rejects ("Unknown name additional_properties").
# Strictness is enforced when we re-validate the response against these
# models — the API call just can't carry the additionalProperties flag.


class _ExtractedClause(BaseModel):
    id: str
    type: ClauseType
    heading: str | None = None
    text: str = Field(min_length=1)
    quote: str = Field(min_length=3, max_length=400)
    page: int = Field(ge=1)


class _ExtractionResult(BaseModel):
    clauses: list[_ExtractedClause] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# PDF text extraction
# --------------------------------------------------------------------------- #


def _extract_pages(pdf_bytes: bytes) -> list[str]:
    """Return per-page text from a PDF. Empty string for image-only pages.

    Multimodal OCR fallback for scanned PDFs lands later; for now scanned-only
    documents will produce empty pages and the LLM will see no content.
    """
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as e:
        raise ValueError(f"Could not read PDF: {e}") from e

    pages: list[str] = []
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except Exception as e:
            logger.warning("pypdf failed on a page: %s", e)
            text = ""
        pages.append(text)
    return pages


def _paginate(pages: list[str], max_chars: int = 120_000) -> str:
    """Build a single LLM-input string with explicit page markers.

    `max_chars` is a coarse guard against blowing past Gemini's token budget
    on huge contracts. ~120k characters ≈ ~30k tokens — well within the Flash
    context window but cheap.
    """
    chunks: list[str] = []
    used = 0
    for i, text in enumerate(pages, start=1):
        header = f"\n\n[Page {i}]\n"
        remaining = max_chars - used - len(header)
        if remaining <= 0:
            chunks.append(f"\n\n[Page {i}] (truncated — exceeded {max_chars} chars)")
            break
        body = text[:remaining]
        chunks.append(header + body)
        used += len(header) + len(body)
    return "".join(chunks).strip()


def _word_count(pages: Iterable[str]) -> int:
    return sum(len(p.split()) for p in pages)


# --------------------------------------------------------------------------- #
# Provenance — locate the LLM's quote inside the source text
# --------------------------------------------------------------------------- #


def _locate(quote: str, page_text: str) -> tuple[int, int] | None:
    """Return (char_start, char_end) of `quote` inside `page_text`.

    First tries an exact match; if that fails (whitespace differences from
    PDF text extraction are common), falls back to a normalized-whitespace
    search and maps the offset back. Returns None if neither works — caller
    must drop the clause as unverifiable.
    """
    idx = page_text.find(quote)
    if idx >= 0:
        return idx, idx + len(quote)

    # Whitespace-normalized fallback. PDFs often inject odd line breaks
    # inside a sentence; collapse runs of whitespace and search again.
    def _norm(s: str) -> tuple[str, list[int]]:
        out_chars: list[str] = []
        out_map: list[int] = []  # out_map[i] = index in original s
        prev_space = False
        for i, ch in enumerate(s):
            if ch.isspace():
                if prev_space:
                    continue
                out_chars.append(" ")
                out_map.append(i)
                prev_space = True
            else:
                out_chars.append(ch)
                out_map.append(i)
                prev_space = False
        return "".join(out_chars), out_map

    norm_page, page_map = _norm(page_text)
    norm_quote, _ = _norm(quote)
    j = norm_page.find(norm_quote)
    if j < 0:
        return None
    start = page_map[j]
    end_idx = j + len(norm_quote) - 1
    end = page_map[end_idx] + 1 if end_idx < len(page_map) else len(page_text)
    return start, end


# --------------------------------------------------------------------------- #
# Public entrypoint
# --------------------------------------------------------------------------- #


async def extract_clauses(filename: str, raw_bytes: bytes) -> AnalyzeResponse:
    """Run the full pipeline: extraction → agent stage (lawyer + adversary +
    consequence + synthesizer) → assembled AnalyzeResponse.

    Falls back to the step-2 fixture when Gemini is not configured, so
    frontend dev keeps working without a key. The fixture already carries
    risks, so the agent stage is skipped in fallback mode.
    """
    settings = get_settings()
    sha = hashlib.sha256(raw_bytes).hexdigest()

    if not is_configured():
        logger.info("Gemini not configured; serving fixture. hash=%s", sha[:12])
        return sample_response(filename=filename, raw_bytes=raw_bytes)

    pages = _extract_pages(raw_bytes)
    page_count = len(pages)
    if page_count == 0:
        raise ValueError("PDF has no pages.")

    total_text_len = sum(len(p) for p in pages)
    if total_text_len < 50:
        # Likely a scanned-only PDF. Multimodal OCR fallback is a later step.
        logger.warning(
            "Very little text extracted (%d chars). Likely scanned PDF — "
            "OCR fallback not yet implemented.",
            total_text_len,
        )

    paginated = _paginate(pages)
    user_prompt = build_extraction_user_prompt(paginated)

    try:
        result = await generate_structured(
            model=settings.gemini_model_flash,
            system_instruction=EXTRACTION_SYSTEM_INSTRUCTION,
            user_prompt=user_prompt,
            response_schema=_ExtractionResult,
            temperature=0.1,
        )
    except LLMNotConfigured:
        # Race: settings said configured but client init disagreed. Fall back.
        logger.warning("LLM unexpectedly not configured at call time; serving fixture.")
        return sample_response(filename=filename, raw_bytes=raw_bytes)
    except LLMError:
        logger.exception("Extraction failed for hash=%s", sha[:12])
        raise

    clauses: list[Clause] = []
    dropped = 0
    for ec in result.clauses:
        if ec.page < 1 or ec.page > page_count:
            logger.warning("Dropping clause %s — page %d out of range", ec.id, ec.page)
            dropped += 1
            continue
        located = _locate(ec.quote, pages[ec.page - 1])
        if located is None:
            logger.warning(
                "Dropping clause %s — quote not found on page %d (potential hallucination)",
                ec.id,
                ec.page,
            )
            dropped += 1
            continue
        char_start, char_end = located
        clauses.append(
            Clause(
                id=ec.id,
                type=ec.type,
                heading=ec.heading,
                text=ec.text,
                citation=SourceCitation(
                    page=ec.page,
                    char_start=char_start,
                    char_end=char_end,
                    quote=ec.quote,
                ),
                risks=[],
            )
        )

    logger.info(
        "extraction hash=%s kept=%d dropped=%d pages=%d",
        sha[:12],
        len(clauses),
        dropped,
        page_count,
    )

    # ----- Step 5 agent stage -----
    enriched = await analyze_clauses(clauses) if clauses else clauses
    overall = overall_severity_of(enriched)
    risks_total = sum(len(c.risks) for c in enriched)
    failed_count = sum(1 for c in enriched if not c.risks)
    logger.info(
        "agents hash=%s clauses=%d risks=%d agent_failures=%d overall=%s",
        sha[:12],
        len(enriched),
        risks_total,
        failed_count,
        overall.value,
    )

    summary = _build_summary(
        clauses=enriched,
        overall=overall,
        agent_failures=failed_count,
    )

    return AnalyzeResponse(
        document=DocumentMeta(
            filename=filename,
            page_count=page_count,
            word_count=_word_count(pages),
            sha256=sha,
        ),
        overall_severity=overall,
        summary=summary,
        clauses=enriched,
    )


def _build_summary(
    *,
    clauses: list[Clause],
    overall: SeverityLevel,
    agent_failures: int,
) -> str:
    """Templated overall summary. A Gemini-generated executive summary could
    land here later if the demo wants one — for now we stay deterministic."""
    flagged = sum(1 for c in clauses if c.risks)
    parts = [
        f"Extracted {len(clauses)} material clause(s); risk analysis ran on "
        f"{flagged} of them."
    ]
    if overall != SeverityLevel.INFO:
        parts.append(f"Overall severity skews {overall.value}.")
    else:
        parts.append("No risks of medium or higher severity surfaced.")
    if agent_failures:
        parts.append(
            f"{agent_failures} clause(s) had their agent stage fail (likely "
            "Gemini quota or transient error); they appear without risk "
            "analysis."
        )
    return " ".join(parts)
