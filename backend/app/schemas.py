"""
Pydantic v2 schemas — the contract between backend and frontend.

This file is the single source of truth for the /analyze response shape.
The frontend mirrors these types in `frontend/src/types/api.ts`. Keep them
in sync when this schema changes.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


# --------------------------------------------------------------------------- #
# Enums — strict, so Gemini outputs can be schema-validated with no slack.
# --------------------------------------------------------------------------- #


class SeverityLevel(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ClauseType(str, Enum):
    NON_COMPETE = "non_compete"
    NON_SOLICITATION = "non_solicitation"
    ARBITRATION = "arbitration"
    JURISDICTION = "jurisdiction"
    IP_ASSIGNMENT = "ip_assignment"
    CONFIDENTIALITY = "confidentiality"
    TERMINATION = "termination"
    AUTO_RENEWAL = "auto_renewal"
    PAYMENT = "payment"
    LIABILITY_LIMITATION = "liability_limitation"
    INDEMNIFICATION = "indemnification"
    WARRANTY = "warranty"
    DATA_COLLECTION = "data_collection"
    DATA_SHARING = "data_sharing"
    GOVERNING_LAW = "governing_law"
    AMENDMENT = "amendment"
    SEVERABILITY = "severability"
    FORCE_MAJEURE = "force_majeure"
    OTHER = "other"


class RiskCategory(str, Enum):
    FINANCIAL = "financial"
    EMPLOYMENT = "employment"
    PRIVACY = "privacy"
    IP = "ip"
    LIABILITY = "liability"
    COMPLIANCE = "compliance"
    OPERATIONAL = "operational"


# --------------------------------------------------------------------------- #
# Primitives
# --------------------------------------------------------------------------- #


class SourceCitation(BaseModel):
    """Pointer back into the uploaded document. Every risk flag must carry one
    so the UI can highlight the exact source sentence (anti-hallucination)."""

    model_config = ConfigDict(extra="forbid")

    page: int = Field(ge=1, description="1-indexed page number in the PDF.")
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    quote: str = Field(min_length=1, description="Exact text excerpted from the page.")


class BenchmarkHit(BaseModel):
    """A similar clause retrieved from the CUAD corpus via Qdrant kNN."""

    model_config = ConfigDict(extra="forbid")

    contract_id: str
    clause_type: ClauseType
    excerpt: str
    similarity: float = Field(ge=0.0, le=1.0)
    delta_explanation: str = Field(
        description="How the user's clause differs from this benchmark."
    )


class ConsequenceScenario(BaseModel):
    """Concrete 'if X happens, you lose $Y' scenario — the differentiator."""

    model_config = ConfigDict(extra="forbid")

    trigger: str = Field(description="The concrete event that activates this scenario.")
    timeline: str = Field(description="When this is likely to bite, e.g. 'month 7'.")
    impact: str = Field(description="Plain-language impact on the user.")
    estimated_cost: str | None = Field(
        default=None,
        description="Best-effort $ or hour estimate. Null when not quantifiable.",
    )


# --------------------------------------------------------------------------- #
# Core analytical units
# --------------------------------------------------------------------------- #


class Risk(BaseModel):
    """A single risk attached to a clause. The output of the
    lawyer/adversary/synthesizer triad plus consequence + benchmark steps."""

    model_config = ConfigDict(extra="forbid")

    id: str
    severity: SeverityLevel
    category: RiskCategory
    title: str
    plain_language: str = Field(description="Non-lawyer explanation.")
    lawyer_view: str = Field(description="Protective interpretation from the user's lawyer.")
    adversary_view: str = Field(description="Worst-case reading from opposing counsel.")
    synthesis: str = Field(description="Reconciled judgment from the synthesizer model.")
    consequences: list[ConsequenceScenario] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(min_length=1)
    benchmark_hits: list[BenchmarkHit] = Field(default_factory=list)
    redline_suggestion: str | None = Field(
        default=None,
        description="Concrete edit the user could push back with during negotiation.",
    )


class Clause(BaseModel):
    """An extracted clause from the uploaded contract."""

    model_config = ConfigDict(extra="forbid")

    id: str
    type: ClauseType
    heading: str | None = None
    text: str
    citation: SourceCitation
    risks: list[Risk] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Top-level response
# --------------------------------------------------------------------------- #


class DocumentMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str
    page_count: int = Field(ge=0)
    word_count: int = Field(ge=0)
    sha256: str = Field(min_length=64, max_length=64)


class AnalyzeResponse(BaseModel):
    """The full /analyze response. Streaming mode (step 8) will emit each
    `Clause` as its own SSE event, but the aggregate shape is unchanged."""

    model_config = ConfigDict(extra="forbid")

    document: DocumentMeta
    overall_severity: SeverityLevel
    summary: str
    clauses: list[Clause]
