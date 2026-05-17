"""
Hardcoded sample response for step 1. Replaced in step 3 by real Gemini output.

The shape here is exhaustive on purpose — every field of the final schema is
populated so the frontend can build against the real surface from day one.
"""

from __future__ import annotations

import hashlib

from .schemas import (
    AnalyzeResponse,
    BenchmarkHit,
    Clause,
    ClauseType,
    ConsequenceScenario,
    DocumentMeta,
    Risk,
    RiskCategory,
    SeverityLevel,
    SourceCitation,
)


def sample_response(filename: str, raw_bytes: bytes) -> AnalyzeResponse:
    sha = hashlib.sha256(raw_bytes).hexdigest()
    size_hint_pages = max(1, len(raw_bytes) // 4000)

    return AnalyzeResponse(
        document=DocumentMeta(
            filename=filename,
            page_count=size_hint_pages,
            word_count=size_hint_pages * 380,
            sha256=sha,
        ),
        overall_severity=SeverityLevel.HIGH,
        summary=(
            "Sample analysis (step 1 — hardcoded). Three clauses were "
            "flagged: an overbroad IP assignment, an aggressive non-compete, "
            "and a one-sided arbitration clause. The combined risk profile "
            "leans heavily against the signer. Replace this with real Gemini "
            "output in step 3."
        ),
        clauses=[
            Clause(
                id="cl_ip_001",
                type=ClauseType.IP_ASSIGNMENT,
                heading="Section 4.2 — Intellectual Property",
                text=(
                    "All inventions, discoveries, improvements, works of authorship, "
                    "and other intellectual property conceived, created, or developed "
                    "by the Employee during the term of employment, whether or not "
                    "during working hours, and whether or not using Company resources, "
                    "shall be the sole and exclusive property of the Company."
                ),
                citation=SourceCitation(
                    page=3,
                    char_start=1240,
                    char_end=1612,
                    quote=(
                        "All inventions ... whether or not during working hours, and "
                        "whether or not using Company resources, shall be the sole and "
                        "exclusive property of the Company."
                    ),
                ),
                risks=[
                    Risk(
                        id="rk_ip_001",
                        severity=SeverityLevel.CRITICAL,
                        category=RiskCategory.IP,
                        title="Off-hours personal inventions become company property",
                        plain_language=(
                            "Anything you build at home, on weekends, with your own "
                            "laptop, in a domain unrelated to your job, can still "
                            "belong to the company. This is unusually broad."
                        ),
                        lawyer_view=(
                            "Standard employment law in many U.S. states (e.g. "
                            "California Labor Code §2870) carves out inventions made "
                            "on personal time without company resources or in "
                            "unrelated fields. The clause likely cannot be enforced "
                            "in those jurisdictions to its full breadth."
                        ),
                        adversary_view=(
                            "Drafted to capture maximum scope; a court outside the "
                            "few protective states will likely enforce it as written. "
                            "Side projects, open-source contributions, and even "
                            "patents filed years later could be claimed."
                        ),
                        synthesis=(
                            "Enforceability varies sharply by jurisdiction, but the "
                            "intent is sweeping. Treat as high risk unless your state "
                            "provides a statutory carve-out — and document personal "
                            "projects in writing before signing."
                        ),
                        consequences=[
                            ConsequenceScenario(
                                trigger=(
                                    "You build a SaaS side project on personal time and "
                                    "the company later claims ownership."
                                ),
                                timeline="months 6–24",
                                impact=(
                                    "Lose equity, control, and ability to commercialize "
                                    "the side project."
                                ),
                                estimated_cost="$50,000–$2,000,000 in lost equity value",
                            ),
                            ConsequenceScenario(
                                trigger="You file a patent after leaving the company.",
                                timeline="1–5 years post-departure",
                                impact=(
                                    "Company asserts ownership and forces assignment "
                                    "or licensing under the trailer clause."
                                ),
                                estimated_cost="$10,000+ in legal fees alone",
                            ),
                        ],
                        citations=[
                            SourceCitation(
                                page=3,
                                char_start=1240,
                                char_end=1612,
                                quote=(
                                    "whether or not during working hours, and whether "
                                    "or not using Company resources"
                                ),
                            )
                        ],
                        benchmark_hits=[
                            BenchmarkHit(
                                contract_id="cuad_emp_0142",
                                clause_type=ClauseType.IP_ASSIGNMENT,
                                excerpt=(
                                    "Inventions created within the scope of employment "
                                    "and using Company resources shall be assigned to "
                                    "Company. Inventions developed on Employee's own "
                                    "time without Company resources and unrelated to "
                                    "Company business are expressly excluded."
                                ),
                                similarity=0.82,
                                delta_explanation=(
                                    "The CUAD benchmark carves out personal-time, "
                                    "unrelated-field work. Your clause does not — it "
                                    "claims everything regardless."
                                ),
                            )
                        ],
                        redline_suggestion=(
                            "Add: 'except inventions developed entirely on Employee's "
                            "own time, without use of Company resources, and that do "
                            "not relate to the Company's business or anticipated "
                            "research and development.'"
                        ),
                    )
                ],
            ),
            Clause(
                id="cl_nc_001",
                type=ClauseType.NON_COMPETE,
                heading="Section 7.1 — Restrictive Covenants",
                text=(
                    "For a period of twenty-four (24) months following termination "
                    "of employment for any reason, Employee shall not, directly or "
                    "indirectly, engage in any business that competes with the "
                    "Company in any geographic market in which the Company operates "
                    "or plans to operate."
                ),
                citation=SourceCitation(
                    page=5,
                    char_start=210,
                    char_end=520,
                    quote=(
                        "For a period of twenty-four (24) months ... in any geographic "
                        "market in which the Company operates or plans to operate."
                    ),
                ),
                risks=[
                    Risk(
                        id="rk_nc_001",
                        severity=SeverityLevel.HIGH,
                        category=RiskCategory.EMPLOYMENT,
                        title="24-month, worldwide non-compete is likely unenforceable but chilling",
                        plain_language=(
                            "Two years is at the long end of what courts accept, and "
                            "'any market the company plans to operate in' has no "
                            "real boundary. Even if a judge would strike it down, "
                            "you'd have to litigate to find out."
                        ),
                        lawyer_view=(
                            "Many U.S. states limit non-competes to 6–12 months, and "
                            "as of 2024 the FTC has attempted a near-total ban "
                            "(currently in litigation). California, Minnesota, North "
                            "Dakota, and Oklahoma void them outright for employees."
                        ),
                        adversary_view=(
                            "Even unenforceable clauses serve as a deterrent. The "
                            "Company can sue to enjoin you, freeze your start date "
                            "at a new employer, and impose six-figure legal costs "
                            "regardless of the merits."
                        ),
                        synthesis=(
                            "Treat as high-risk because of the chilling effect, not "
                            "necessarily the enforceability. Negotiate the term down "
                            "to 6 months and bound the geography before signing."
                        ),
                        consequences=[
                            ConsequenceScenario(
                                trigger=(
                                    "You leave for a competitor and the company seeks "
                                    "a preliminary injunction."
                                ),
                                timeline="weeks 1–6 after resignation",
                                impact=(
                                    "Your start date at the new employer is delayed or "
                                    "rescinded; offer may be withdrawn."
                                ),
                                estimated_cost="$80,000–$300,000 in lost comp + legal",
                            )
                        ],
                        citations=[
                            SourceCitation(
                                page=5,
                                char_start=210,
                                char_end=520,
                                quote="twenty-four (24) months",
                            )
                        ],
                        benchmark_hits=[
                            BenchmarkHit(
                                contract_id="cuad_emp_0317",
                                clause_type=ClauseType.NON_COMPETE,
                                excerpt=(
                                    "For a period of twelve (12) months ... within a "
                                    "fifty (50) mile radius of any Company office."
                                ),
                                similarity=0.74,
                                delta_explanation=(
                                    "Benchmark is 12 months with a 50-mile geographic "
                                    "limit. Yours is 24 months with no geographic limit."
                                ),
                            )
                        ],
                        redline_suggestion=(
                            "Reduce term to 6 months. Replace 'plans to operate' with "
                            "'actively operates as of the termination date'. Add a "
                            "garden-leave clause requiring continued salary during "
                            "the restriction."
                        ),
                    )
                ],
            ),
            Clause(
                id="cl_arb_001",
                type=ClauseType.ARBITRATION,
                heading="Section 12 — Dispute Resolution",
                text=(
                    "Any dispute arising out of or relating to this Agreement shall "
                    "be resolved exclusively by binding arbitration administered by "
                    "the American Arbitration Association in the state of Delaware. "
                    "The Employee expressly waives any right to a jury trial or to "
                    "participate in any class action."
                ),
                citation=SourceCitation(
                    page=9,
                    char_start=80,
                    char_end=410,
                    quote=(
                        "binding arbitration administered by the American Arbitration "
                        "Association in the state of Delaware ... waives any right to "
                        "a jury trial or to participate in any class action."
                    ),
                ),
                risks=[
                    Risk(
                        id="rk_arb_001",
                        severity=SeverityLevel.MEDIUM,
                        category=RiskCategory.LIABILITY,
                        title="Forced Delaware arbitration + class-action waiver",
                        plain_language=(
                            "If something goes wrong, you can't sue in your home state, "
                            "can't have a jury, and can't join with other employees in "
                            "a class action. Each fight is yours alone, in Delaware."
                        ),
                        lawyer_view=(
                            "Arbitration clauses are routinely enforced post-AT&T v. "
                            "Concepcion. Some carve-outs exist for sexual harassment "
                            "claims under the Ending Forced Arbitration Act (2022)."
                        ),
                        adversary_view=(
                            "Travel and AAA filing costs alone can exceed the value "
                            "of small claims, deterring legitimate disputes. The "
                            "class-action waiver eliminates collective leverage."
                        ),
                        synthesis=(
                            "Standard but unfavorable. Negotiate for arbitration in "
                            "your home state and removal of the class-action waiver, "
                            "or at minimum cost-shifting so the company pays AAA fees."
                        ),
                        consequences=[
                            ConsequenceScenario(
                                trigger="Wage dispute under $20,000.",
                                timeline="any time during employment",
                                impact=(
                                    "Cost of pursuing arbitration in Delaware exceeds "
                                    "the recoverable amount; claim goes unfiled."
                                ),
                                estimated_cost="$15,000+ in fees and travel",
                            )
                        ],
                        citations=[
                            SourceCitation(
                                page=9,
                                char_start=80,
                                char_end=410,
                                quote="in the state of Delaware",
                            )
                        ],
                        benchmark_hits=[],
                        redline_suggestion=(
                            "Change venue to Employee's state of residence. Strike the "
                            "class-action waiver. Add a fee-shifting provision making "
                            "the Company responsible for all AAA administrative fees."
                        ),
                    )
                ],
            ),
        ],
    )
