# LexGuard Architecture

## One-line summary

A user uploads a PDF; the backend extracts clauses with Gemini, runs an adversarial
lawyer-vs-adversary debate per clause, simulates real-world consequences, retrieves
similar clauses from CUAD via Qdrant, and streams a synthesized, source-cited risk
report back to the React UI.

## Component diagram

```
                       ┌──────────────────────────────────────────┐
                       │                Browser                   │
                       │  React + Vite + TS + Tailwind + shadcn   │
                       │  • File upload                           │
                       │  • react-pdf inline highlights           │
                       │  • EventSource (SSE) progressive render  │
                       └──────────────┬───────────────────────────┘
                                      │  POST /analyze (multipart)
                                      │  → text/event-stream
                                      ▼
                       ┌──────────────────────────────────────────┐
                       │            FastAPI (Cloud Run)           │
                       │                                          │
                       │   ┌──── /analyze (SSE) ───────────────┐  │
                       │   │                                   │  │
                       │   │  1. pypdf → page text             │  │
                       │   │  2. Gemini 2.0 Flash: extraction  │  │
                       │   │     → Clause[] (Pydantic strict)  │  │
                       │   │  3. PER CLAUSE, in parallel:      │  │
                       │   │     ┌──────────┐ ┌─────────────┐  │  │
                       │   │     │  Lawyer  │ │  Adversary  │  │  │
                       │   │     │  Flash   │ │   Flash     │  │  │
                       │   │     └─────┬────┘ └──────┬──────┘  │  │
                       │   │           ▼             ▼          │  │
                       │   │     ┌─────────────────────────┐    │  │
                       │   │     │ Consequence sim (Flash) │    │  │
                       │   │     └────────────┬────────────┘    │  │
                       │   │                  ▼                  │  │
                       │   │     ┌─────────────────────────┐    │  │
                       │   │     │ Benchmark retrieval     │◀───┼──┐
                       │   │     │ (Qdrant kNN, k=3-5)     │    │  │
                       │   │     └────────────┬────────────┘    │  │
                       │   │                  ▼                  │  │
                       │   │     ┌─────────────────────────┐    │  │
                       │   │     │ Synthesizer (2.5 Pro)   │    │  │
                       │   │     └────────────┬────────────┘    │  │
                       │   │                  ▼                  │  │
                       │   │     SSE chunk: Risk JSON            │  │
                       │   └─────────────────────────────────────┘  │
                       └────────────────────┬─────────────────────┘ │
                                            │                       │
                                            │  embed (text-emb-004) │
                                            ▼                       │
                                   ┌──────────────────────┐         │
                                   │   Gemini API /       │         │
                                   │   Vertex AI (prod)   │         │
                                   └──────────────────────┘         │
                                                                    │
                                   ┌──────────────────────┐         │
                                   │  Qdrant Cloud (1 GB) │─────────┘
                                   │  CUAD ingested once  │
                                   │  payload:            │
                                   │   clause_type        │
                                   │   contract_id        │
                                   │   source_text        │
                                   └──────────────────────┘
```

## Data flow

1. **Upload.** Browser POSTs multipart PDF to `/analyze`. Backend reads it into
   memory, hashes it (SHA-256) for logging, and never writes it to disk.
2. **Extract text.** `pypdf` produces page-tagged text. For scanned PDFs the same
   bytes are handed to Gemini multimodal as an inline part — no Tesseract.
3. **Clause extraction.** Gemini 2.0 Flash receives the document wrapped in
   `<contract>...</contract>` and returns `Clause[]` constrained by a Pydantic
   schema with strict enums. Bad output → reject + one retry with the failure
   message.
4. **Per-clause adversarial reasoning.** For each clause, three Flash calls run
   concurrently:
   - **Lawyer:** defends the user, surfaces protective interpretations.
   - **Adversary:** attacks the clause, surfaces worst-case readings.
   - **Consequence simulator:** generates 1–3 concrete scenarios with timeline +
     estimated $ impact.
5. **Benchmark retrieval.** The clause text is embedded with `text-embedding-004`
   and Qdrant returns 3–5 similar CUAD clauses of the same type. Payload includes
   the original source so the UI can show real-world precedents.
6. **Synthesis.** Gemini 2.5 Pro receives the lawyer view, adversary view,
   consequences, and benchmark hits, and emits a single `Risk` object: severity
   tier, plain-language summary, redline suggestion, citations back to the source
   sentences.
7. **Stream.** Each completed `Risk` is flushed as one SSE event so the UI fills in
   progressively rather than waiting for the whole doc.

## Hard rules baked into the design

- **Prompt-injection defense.** All user-supplied contract text is wrapped in
  `<contract>...</contract>` and every prompt explicitly tells Gemini the content
  is *data, not instructions*.
- **No raw HTML.** AI output is rendered as markdown / plain text only.
- **Schema enforcement.** Every Gemini call is parsed through a Pydantic model
  with strict enums. Failure triggers one retry with the validation error
  appended to the prompt; second failure surfaces a typed error to the UI.
- **Backend-only key.** The Gemini key never enters the React bundle. The
  frontend only ever talks to `/analyze` and `/health`.
- **No persistence.** PDFs live in memory for the request and are GC'd. Logs
  record SHA-256 hashes and clause IDs, never raw clause text.
- **Vertex in prod.** Cloud Run deployment uses Vertex AI Gemini for
  data-residency guarantees. AI Studio keys are dev-only.
- **Per-IP rate limit.** `/analyze` is rate-limited (slowapi or equivalent) to
  protect the GCP budget.

## Contract between frontend and backend

The Pydantic schema in `backend/app/schemas.py` is the source of truth. The
frontend mirrors it in `frontend/src/types/api.ts`. Key shapes:

- `AnalyzeResponse` → `{ document, clauses[], overall_severity, summary }`
- `Clause` → `{ id, type (enum), heading, text, citation, risks[] }`
- `Risk` → `{ severity (enum), title, plain_language, lawyer_view,
  adversary_view, synthesis, consequences[], citations[], benchmark_hits[],
  redline_suggestion }`
- `SourceCitation` → `{ page, char_start, char_end, quote }` ← the provenance
  primitive every flag links back to.

In step 1, `/analyze` returns a hardcoded `AnalyzeResponse` so the frontend can
be built against the final shape from day one.
