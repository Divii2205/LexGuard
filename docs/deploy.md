# LexGuard deploy runbook (hackathon edition)

Total time: ~15 minutes once `gcloud` and `vercel` CLIs are installed and
authenticated.

```
Frontend  →  Vercel       (static, free tier)
Backend   →  Cloud Run    (containers, scales to zero, ~free at hackathon load)
Secrets   →  Secret Manager
Budget    →  $3 alert on the GCP project
```

The order matters: deploy the backend FIRST to get its public URL, then deploy
the frontend with that URL, then patch the backend CORS to allow the Vercel URL.

---

## 0. Prerequisites (one-time)

```powershell
# gcloud — https://cloud.google.com/sdk/docs/install
gcloud --version

# vercel CLI
npm install -g vercel
vercel --version

# Authenticate
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
vercel login
```

Confirm `YOUR_PROJECT_ID` is the GCP project whose billing account you enabled
for the Gemini quota fix.

---

## 1. Enable required Google APIs (one-time per project)

```powershell
gcloud services enable `
  run.googleapis.com `
  cloudbuild.googleapis.com `
  artifactregistry.googleapis.com `
  secretmanager.googleapis.com
```

---

## 2. Upload the Gemini API key as a secret

```powershell
# Interactive (recommended — never put the key in a script):
gcloud secrets create gemini-api-key --replication-policy=automatic
# Then update with a new version:
gcloud secrets versions add gemini-api-key --data-file=-
# Paste the key, press Enter, then Ctrl-Z and Enter on Windows to finish.
```

Or one-shot (replace `YOUR_KEY` — be aware it lands in shell history):

```powershell
"YOUR_KEY" | gcloud secrets create gemini-api-key --replication-policy=automatic --data-file=-
```

Grant the Cloud Run default service account read access on the secret:

```powershell
$PROJECT_NUMBER = gcloud projects describe (gcloud config get-value project) --format="value(projectNumber)"
$SA = "$PROJECT_NUMBER-compute@developer.gserviceaccount.com"
gcloud secrets add-iam-policy-binding gemini-api-key `
  --member="serviceAccount:$SA" `
  --role="roles/secretmanager.secretAccessor"
```

---

## 3. Deploy the backend to Cloud Run

```powershell
cd D:\Users\user\Desktop\LexGuard\backend

gcloud run deploy lexguard-api `
  --source . `
  --region us-central1 `
  --allow-unauthenticated `
  --memory 1Gi `
  --cpu 1 `
  --timeout 300 `
  --concurrency 4 `
  --max-instances 3 `
  --set-env-vars="LEXGUARD_CORS_ORIGINS=https://placeholder.vercel.app,ANALYZE_RATE_PER_MIN=10" `
  --set-secrets="GEMINI_API_KEY=gemini-api-key:latest"
```

What this does:
- Builds the image from `backend/Dockerfile` using Cloud Build (no local Docker needed).
- Deploys to Cloud Run, public, scales-to-zero.
- Mounts the secret as an env var (the app already reads `GEMINI_API_KEY`).
- 5-minute request timeout (synthesizer + agents can run long on big docs).
- Concurrency 4 + max-instances 3 keeps costs bounded under burst.

At the end gcloud prints a service URL like:

```
Service URL: https://lexguard-api-XXXXXXXXXX-uc.a.run.app
```

Smoke test:

```powershell
$URL = "https://lexguard-api-XXXXXXXXXX-uc.a.run.app"
Invoke-RestMethod "$URL/health" | ConvertTo-Json
# Expect: gemini_configured: true
```

---

## 4. Deploy the frontend to Vercel

```powershell
cd D:\Users\user\Desktop\LexGuard\frontend

# First deploy — Vercel detects Vite, prompts for project name. Accept defaults.
vercel

# Set the backend URL (paste the URL from step 3):
vercel env add VITE_BACKEND_URL production
# Paste: https://lexguard-api-XXXXXXXXXX-uc.a.run.app
# (No trailing slash.)

# Re-deploy with the new env var:
vercel --prod
```

Vercel prints a URL like `https://lexguard.vercel.app`. Open it and confirm
the UI loads. Uploading will still fail at this point because the backend's
CORS only allows the placeholder origin — fix that next.

---

## 5. Patch backend CORS to allow the Vercel URL

```powershell
$VERCEL_URL = "https://lexguard.vercel.app"   # replace with your actual URL
$PREVIEW = "https://*.vercel.app"             # optional — allow preview deploys

gcloud run services update lexguard-api `
  --region us-central1 `
  --update-env-vars="LEXGUARD_CORS_ORIGINS=$VERCEL_URL"
```

Note: FastAPI's `CORSMiddleware` does not expand wildcards like `*.vercel.app`.
If you want preview deploys to work, list each one explicitly (comma-separated)
or temporarily set `LEXGUARD_CORS_ORIGINS=*` for the demo period.

Reload your Vercel page, upload a PDF — it should hit Cloud Run end-to-end.

---

## 6. Set the $3 budget alert

```powershell
$BILLING = (gcloud billing projects describe (gcloud config get-value project) --format="value(billingAccountName)") -replace "billingAccounts/", ""

gcloud billing budgets create `
  --billing-account=$BILLING `
  --display-name="lexguard-hackathon" `
  --budget-amount=3 `
  --threshold-rule=percent=50 `
  --threshold-rule=percent=90 `
  --threshold-rule=percent=100
```

Or via console: <https://console.cloud.google.com/billing/budgets>

---

## Quick re-deploy (after code changes)

```powershell
# Backend
cd backend
gcloud run deploy lexguard-api --source . --region us-central1

# Frontend
cd frontend
vercel --prod
```

## Common gotchas

- **CORS error in browser console** → backend's `LEXGUARD_CORS_ORIGINS` doesn't include the exact Vercel URL (scheme + host, no trailing slash).
- **502 from backend** → check Cloud Run logs: `gcloud run services logs read lexguard-api --region us-central1 --limit 50`
- **First request slow (~5–10s)** → cold start. Add `--min-instances=1` to keep one warm (~$5/mo) only if needed for demo polish.
- **`Permission denied` reading secret** → step 2's IAM binding didn't apply. Re-run the `gcloud secrets add-iam-policy-binding` command.
- **`429 RESOURCE_EXHAUSTED` after deploy** → same Gemini quota issue as local. Make sure billing is on the same project the Cloud Run service runs in (it is, by default).
