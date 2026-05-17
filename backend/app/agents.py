"""
Step 5 — adversarial multi-agent reasoning over each extracted clause.

For every Clause we run, in parallel:
    - lawyer agent      (Gemini 2.0 Flash) — protective interpretation
    - adversary agent   (Gemini 2.0 Flash) — worst-case reading
    - consequence sim   (Gemini 2.0 Flash) — concrete $/timeline scenarios

…then the synthesizer (Gemini 2.5 Pro) reconciles those three perspectives
into a single Risk attached to the clause.

Concurrency across clauses is capped by a semaphore so we don't blow Gemini
RPM limits on a 15-clause document. Within a clause, the three Flash calls
fan out with asyncio.gather.

Per-clause failures are isolated — if Gemini errors on one clause, that
clause keeps risks=[] and the rest of the document is still returned.
"""

from __future__ import annotations

import asyncio
import logging

from pydantic import BaseModel, Field

from .config import get_settings
from .llm import LLMError, generate_structured
from .prompts import (
    ADVERSARY_SYSTEM_INSTRUCTION,
    CONSEQUENCE_SYSTEM_INSTRUCTION,
    LAWYER_SYSTEM_INSTRUCTION,
    SYNTHESIZER_SYSTEM_INSTRUCTION,
    build_agent_user_prompt,
    build_synthesizer_user_prompt,
)
from .schemas import (
    Clause,
    ConsequenceScenario,
    Risk,
    RiskCategory,
    SeverityLevel,
)

logger = logging.getLogger("lexguard.agents")

_CLAUSE_CONCURRENCY = 3  # how many clauses can hit Gemini at once


# --------------------------------------------------------------------------- #
# Internal Gemini-facing schemas (no `extra="forbid"` — see llm.py comment).
# These mirror the public types in schemas.py but are kept separate so the
# Gemini-bound shape is auditable in one place and any drift is intentional.
# --------------------------------------------------------------------------- #


class _LawyerOutput(BaseModel):
    lawyer_view: str = Field(min_length=1)
    protective_interpretations: list[str] = Field(default_factory=list)


class _AdversaryOutput(BaseModel):
    adversary_view: str = Field(min_length=1)
    worst_case_scenarios: list[str] = Field(default_factory=list)


class _GeminiConsequence(BaseModel):
    trigger: str = Field(min_length=1)
    timeline: str = Field(min_length=1)
    impact: str = Field(min_length=1)
    estimated_cost: str | None = None


class _ConsequenceOutput(BaseModel):
    consequences: list[_GeminiConsequence] = Field(default_factory=list)


class _SynthesizedRisk(BaseModel):
    severity: SeverityLevel
    category: RiskCategory
    title: str = Field(min_length=1, max_length=120)
    plain_language: str = Field(min_length=1)
    synthesis: str = Field(min_length=1)
    redline_suggestion: str | None = None


# --------------------------------------------------------------------------- #
# Individual agent calls
# --------------------------------------------------------------------------- #


async def _run_lawyer(clause: Clause) -> _LawyerOutput:
    s = get_settings()
    return await generate_structured(
        model=s.gemini_model_flash,
        system_instruction=LAWYER_SYSTEM_INSTRUCTION,
        user_prompt=build_agent_user_prompt(
            clause_type=clause.type.value,
            heading=clause.heading,
            clause_text=clause.text,
        ),
        response_schema=_LawyerOutput,
        temperature=0.3,
    )


async def _run_adversary(clause: Clause) -> _AdversaryOutput:
    s = get_settings()
    return await generate_structured(
        model=s.gemini_model_flash,
        system_instruction=ADVERSARY_SYSTEM_INSTRUCTION,
        user_prompt=build_agent_user_prompt(
            clause_type=clause.type.value,
            heading=clause.heading,
            clause_text=clause.text,
        ),
        response_schema=_AdversaryOutput,
        temperature=0.4,
    )


async def _run_consequence(clause: Clause) -> _ConsequenceOutput:
    s = get_settings()
    return await generate_structured(
        model=s.gemini_model_flash,
        system_instruction=CONSEQUENCE_SYSTEM_INSTRUCTION,
        user_prompt=build_agent_user_prompt(
            clause_type=clause.type.value,
            heading=clause.heading,
            clause_text=clause.text,
        ),
        response_schema=_ConsequenceOutput,
        temperature=0.3,
    )


async def _run_synthesizer(
    clause: Clause,
    lawyer: _LawyerOutput,
    adversary: _AdversaryOutput,
    consequence: _ConsequenceOutput,
) -> _SynthesizedRisk:
    s = get_settings()
    return await generate_structured(
        model=s.gemini_model_pro,
        system_instruction=SYNTHESIZER_SYSTEM_INSTRUCTION,
        user_prompt=build_synthesizer_user_prompt(
            clause_type=clause.type.value,
            heading=clause.heading,
            clause_text=clause.text,
            lawyer_block=_format_lawyer(lawyer),
            adversary_block=_format_adversary(adversary),
            consequences_block=_format_consequences(consequence),
        ),
        response_schema=_SynthesizedRisk,
        temperature=0.2,
    )


# --------------------------------------------------------------------------- #
# Per-clause orchestration
# --------------------------------------------------------------------------- #


async def _analyze_one(clause: Clause) -> Clause:
    """Run the four-agent pipeline for a single clause. Returns the same
    clause with `risks` populated. On failure, returns it with risks=[]."""
    try:
        lawyer, adversary, consequence = await asyncio.gather(
            _run_lawyer(clause),
            _run_adversary(clause),
            _run_consequence(clause),
        )
    except LLMError as e:
        logger.warning("Agent stage failed for clause %s: %s", clause.id, e)
        return clause

    try:
        synth = await _run_synthesizer(clause, lawyer, adversary, consequence)
    except LLMError as e:
        logger.warning("Synthesizer failed for clause %s: %s", clause.id, e)
        return clause

    risk = Risk(
        id=f"rk_{clause.id}_001",
        severity=synth.severity,
        category=synth.category,
        title=synth.title,
        plain_language=synth.plain_language,
        lawyer_view=lawyer.lawyer_view,
        adversary_view=adversary.adversary_view,
        synthesis=synth.synthesis,
        consequences=[
            ConsequenceScenario(
                trigger=c.trigger,
                timeline=c.timeline,
                impact=c.impact,
                estimated_cost=c.estimated_cost,
            )
            for c in consequence.consequences
        ],
        citations=[clause.citation],  # the clause's own source citation
        benchmark_hits=[],  # filled in step 6 (Qdrant retrieval)
        redline_suggestion=synth.redline_suggestion,
    )

    return clause.model_copy(update={"risks": [risk]})


async def analyze_clauses(clauses: list[Clause]) -> list[Clause]:
    """Run the agent pipeline across all clauses, capped at
    `_CLAUSE_CONCURRENCY` concurrent clauses (each one fans out to 3 parallel
    Flash calls + 1 Pro synthesis)."""
    if not clauses:
        return clauses

    semaphore = asyncio.Semaphore(_CLAUSE_CONCURRENCY)

    async def _guarded(c: Clause) -> Clause:
        async with semaphore:
            return await _analyze_one(c)

    results = await asyncio.gather(*(_guarded(c) for c in clauses))
    return list(results)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def overall_severity_of(clauses: list[Clause]) -> SeverityLevel:
    """Pick the max severity across all risks. Falls back to INFO if no
    risks were produced (extraction-only state)."""
    order = {
        SeverityLevel.CRITICAL: 4,
        SeverityLevel.HIGH: 3,
        SeverityLevel.MEDIUM: 2,
        SeverityLevel.LOW: 1,
        SeverityLevel.INFO: 0,
    }
    worst: SeverityLevel = SeverityLevel.INFO
    for c in clauses:
        for r in c.risks:
            if order[r.severity] > order[worst]:
                worst = r.severity
    return worst


def _format_lawyer(out: _LawyerOutput) -> str:
    bullets = "\n".join(f"- {p}" for p in out.protective_interpretations) or "(none)"
    return f"View:\n{out.lawyer_view}\n\nProtective interpretations:\n{bullets}"


def _format_adversary(out: _AdversaryOutput) -> str:
    bullets = "\n".join(f"- {s}" for s in out.worst_case_scenarios) or "(none)"
    return f"View:\n{out.adversary_view}\n\nWorst-case scenarios:\n{bullets}"


def _format_consequences(out: _ConsequenceOutput) -> str:
    if not out.consequences:
        return "(no concrete scenarios produced)"
    lines = []
    for i, c in enumerate(out.consequences, start=1):
        cost = c.estimated_cost or "n/a"
        lines.append(
            f"{i}. Trigger: {c.trigger}\n   Timeline: {c.timeline}\n"
            f"   Impact: {c.impact}\n   Estimated cost: {cost}"
        )
    return "\n".join(lines)
