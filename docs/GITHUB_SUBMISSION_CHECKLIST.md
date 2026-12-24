# GitHub Public Submission Checklist – Twiggy Genie

## 1. Repository Hygiene & Secrets Audit
- [x] Zero API keys, JWT secrets, Bearer tokens, or passwords in commit-candidate files (`0` hits in scan).
- [x] Zero local Windows user paths (`C:/Users/...`) in documentation (`0` hits after converting links to relative repo paths).
- [x] `.gitignore` excludes `.env`, `.env.local`, `frontend/.env`, `frontend/.env.local`, `*.db`, `*.tsbuildinfo`, `twiggy_genie_v1.zip`, `__pycache__/`, `.pytest_cache/`, `frontend/node_modules/`, `frontend/dist/`, and `*.log`.
- [x] `.env.example` and `frontend/.env.example` provide clean placeholder templates.

## 2. Dataset & Reproducibility
- [x] `twiggy_genie_v1/` and `twiggy_genie_v1.zip` are excluded from public Git via `.gitignore` because the challenge bundle (`twiggy_genie_v1/README.md`) does not grant explicit public redistribution rights.
- [x] Setup instructions for obtaining and placing `twiggy_genie_v1/` from the India AI Open Round 2 portal are preserved in [`README.md`](../README.md).
- [x] `backend/requirements.txt` and `frontend/package.json` + `frontend/package-lock.json` allow deterministic installation in a fresh clone.

## 3. Documentation & Reports
- [x] `README.md` — Project overview, Genie agent architecture, Gemini configuration, environment variables, REST & MCP endpoints, local setup, evaluation results, and known limitations.
- [x] `ARCHITECTURE.md` — End-to-end backend, agent-to-tool, frontend-to-agent, and Render/Vercel PostgreSQL architecture.
- [x] `DATASET_ANALYSIS.md` — Full schema, distribution, discrepancy, and prompt-injection analysis.
- [x] `docs/MCP_TEST_REPORT.md` — Verified official `@modelcontextprotocol/inspector --cli` test report across all 8 MCP tools and confirmation security checks.
- [x] `docs/DEPLOYMENT_CHECKLIST.md` — Render + Vercel + PostgreSQL deployment guide.
- [x] `evals/results/latest_results.json` & `evals/results/latest_report.md` — Genuine 40/40 live Gemini benchmark results (verified `0` tokens/secrets inside).

## 4. Production Readiness
- [x] `render.yaml` and `frontend/vercel.json` present.
- [x] `frontend/src/services/api.ts` reads `VITE_API_BASE_URL` with local dev fallback only.
- [x] `backend/app/database.py` normalizes `postgres://` and `postgresql://` for Render PostgreSQL.
- [x] `backend/app/main.py` exposes `mcp-session-id` in CORS for remote MCP Inspector clients.

## 5. Pre-Push Verification Commands
Run before pushing:
```bash
git status
python -m pytest backend/tests/ -v
cd frontend && npm ci && npm run typecheck && npm run build
```
