# LexGuard

**AI Rights & Contract Intelligence System** — upload a contract, get an explainable, source-cited risk report powered by adversarial multi-agent reasoning over Gemini.

> Status: **Step 3 — real Gemini clause extraction.** Backend extracts clauses from uploaded PDFs via Gemini 2.0 Flash with Pydantic-validated structured output and a server-side provenance check (the model's `quote` must be findable in the source PDF, else the clause is dropped). Without a `GEMINI_API_KEY` it falls back to the step-2 fixture so frontend dev keeps working offline. Risk analysis (lawyer / adversary / consequences) lands in step 5. See [docs/architecture.md](docs/architecture.md).

---

## Repo layout

```
LexGuard/
├── backend/          FastAPI + Pydantic v2, Gemini agents, Qdrant retrieval
├── frontend/         React + Vite + TS + Tailwind + shadcn/ui
├── docs/             Architecture + design notes
├── Problem Statement.md
├── CLAUDE.md         Guidance for Claude Code sessions
└── README.md
```

## Prerequisites

| Tool    | Version       | Notes                                                          |
| ------- | ------------- | -------------------------------------------------------------- |
| Python  | 3.11 (target) | 3.10 works for local dev; Cloud Run image is pinned to 3.11    |
| Node    | ≥ 20          | Vite 5+ requirement                                            |
| Qdrant  | Cloud free    | 1 GB free tier — created in step 6                             |
| Gemini  | API key       | AI Studio key for local dev, Vertex AI in prod (data residency) |

## First-time setup (Windows / PowerShell)

```powershell
# Backend
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

# Frontend (new terminal)
cd frontend
npm install
Copy-Item .env.example .env
```

## Run both dev servers

```powershell
# Terminal 1 — backend on :8000
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend on :5173
cd frontend
npm run dev
```

Open <http://localhost:5173>, drop in a PDF, and you should see the hardcoded analysis render.

## Smoke test the backend on its own

```powershell
# Health
Invoke-RestMethod http://localhost:8000/health

# Analyze (multipart upload of any file — content is ignored in step 1)
$form = @{ file = Get-Item "Problem Statement.md" }
Invoke-RestMethod -Uri http://localhost:8000/analyze -Method Post -Form $form | ConvertTo-Json -Depth 8
```

## Environment variables

See `backend/.env.example` and `frontend/.env.example`. The Gemini key is **backend-only** and never reaches the browser.

### Enabling real Gemini extraction

1. Get an AI Studio key at <https://aistudio.google.com/apikey>.
2. `Copy-Item backend\.env.example backend\.env` and set `GEMINI_API_KEY=...`.
3. Restart `uvicorn`. `/health` will report `"gemini_configured": true`.
4. Without a key the backend still serves the fixture — no error, just a `INFO` log line saying it fell back.

## Build order

Tracked in [`CLAUDE.md`](CLAUDE.md). TL;DR: **1.** scaffold → **2.** hardcoded /analyze → **3.** real extraction → **4.** PDF highlights → **5.** adversarial agents → **6.** CUAD + Qdrant → **7.** report UI → **8.** SSE streaming → **9.** deploy.

## License

Hackathon project. No license declared yet.
