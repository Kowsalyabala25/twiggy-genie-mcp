# Twiggy Genie – AI-Powered Food Ordering over MCP

Production-ready food ordering backend, Streamable HTTP MCP server, Gemini-powered conversational AI agent, and end-to-end evaluation engine built for the **India AI Open Round 2 – AI Engineer** challenge.

---

## 1. System Components

1. **Twiggy Commerce API (`backend/app/api/`)**: FastAPI + SQLAlchemy backend seeded with `120` restaurants, `3,000` dishes, and `40` evaluation scenarios from [`twiggy_genie_v1/`](twiggy_genie_v1/README.md).
2. **Remote MCP Server (`backend/app/mcp/server.py`)**: Streamable HTTP endpoint at `/mcp` (`GET`/`POST`/`DELETE`) using the official Python `mcp` SDK (`MCPServer`), authenticated via Bearer token, exposing the 8 exact tools.
3. **Genie AI Agent (`backend/app/agent/`)**: Gemini native function-calling orchestrator backing `POST /api/chat` (JSON + Server-Sent Events streaming) with persistent multi-turn conversation context and real tool execution traces.
4. **Evaluation Engine (`evals/`)**: Automated runner executing scenarios from [`twiggy_genie_v1/intents.json`](twiggy_genie_v1/intents.json) against isolated user profiles and verifying actual SQLAlchemy database state.

See [DATASET_ANALYSIS.md](DATASET_ANALYSIS.md) and [ARCHITECTURE.md](ARCHITECTURE.md) for schema inspection and design details.

---

## 2. Genie Agent Architecture

- [`backend/app/agent/prompts.py`](backend/app/agent/prompts.py): Builds system instructions anchored to the authenticated user's profile (`diet`, `allergens`, `city`, `address`, `default_budget`) and prompt-injection defenses.
- [`backend/app/agent/tools.py`](backend/app/agent/tools.py): Defines Gemini `FunctionDeclaration` schemas for the 8 tools and `AgentToolExecutor`, which calls the exact same `catalog`, `cart`, and `orders` services used by REST and MCP.
- [`backend/app/agent/conversation.py`](backend/app/agent/conversation.py): Persists user-scoped `Conversation` and `ConversationMessage` records (including serialized `tool_calls` traces) in SQLAlchemy.
- [`backend/app/agent/service.py`](backend/app/agent/service.py): Executes up to 8 Gemini function-calling rounds, records real `duration_ms`, token counts, and estimated USD cost, and yields SSE events (`conversation`, `tool_start`, `tool_result`, `final`).
- [`backend/app/agent/schemas.py`](backend/app/agent/schemas.py): Typed Pydantic v2 request/response and tool trace schemas.

---

## 3. Gemini Configuration & Environment Variables

Copy [`.env.example`](.env.example) to `.env` in the repository root:

```ini
DATABASE_URL=sqlite:///./twiggy_genie.db
SECRET_KEY=change-me-to-a-long-random-secret-key
ACCESS_TOKEN_EXPIRE_MINUTES=1440
CONFIRMATION_TOKEN_TTL_MINUTES=10
ORDER_SIM_SPEED_MULTIPLIER=1.0
GEMINI_API_KEY=your-gemini-api-key-here
GEMINI_MODEL=gemini-2.5-flash
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
DATASET_DIR=twiggy_genie_v1
```

- `GEMINI_API_KEY` is read strictly on the backend via `pydantic-settings` ([`backend/app/config.py`](backend/app/config.py)) and never exposed to clients.
- If `GEMINI_API_KEY` is missing, `POST /api/chat` returns HTTP `503 Service Unavailable` rather than fabricating AI responses.

---

## 4. API Endpoint Documentation

### Authentication & Evaluation
- `POST /api/auth/register` — Register user profile (`name`, `address`, `city`, `diet`, `allergens`, `default_budget`) and return Bearer JWT.
- `POST /api/auth/login` — Authenticate and return Bearer JWT.
- `GET /api/auth/me` / `PATCH /api/auth/me` — Read or update authenticated user profile.
- `POST /api/eval/token` — Provision an isolated evaluation user (`diet`, `allergens`, `city`, `budget`) and return `{"token": "..."}`.

### Commerce API
- `GET /api/restaurants` — Filter by `city`, `cuisine`, `query`, `veg_only`, `jain_only`, `max_price`, `min_rating`, `max_spice`, `exclude_allergens`, `max_eta_minutes`, `open_only`.
- `GET /api/restaurants/{restaurant_id}` — Restaurant details + distance/ETA.
- `GET /api/restaurants/{restaurant_id}/menu` — Filtered menu respecting dietary/allergen guardrails.
- `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{dish_id}`, `DELETE /api/cart/items/{dish_id}`, `DELETE /api/cart` — User-scoped cart management with guardrail validation.
- `POST /api/orders/preview` — Validate cart and issue an expiring, single-use `confirmation_id`.
- `POST /api/orders` — Place order using valid `confirmation_id` (and `high_value_confirmed=true` if total > ₹2,000).
- `GET /api/orders`, `GET /api/orders/{order_id}`, `POST /api/orders/{order_id}/cancel` — Deterministic order tracking (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED`) and cancellation (`PLACED` / `ACCEPTED` only).

### Genie Chat API
- `POST /api/chat` — Authenticated conversational endpoint accepting `{"message": "...", "conversation_id": optional, "stream": bool}`.
  - Supports JSON (`ChatResponse` with `message`, `tool_calls`, `cart`, `preview`, `order`, `usage`) and SSE streaming (`stream: true` or `Accept: text/event-stream`).
- `GET /api/chat/conversations` — List authenticated user's conversations.
- `GET /api/chat/conversations/{conversation_id}` — Retrieve user-owned message history and tool execution traces.

### Health & Remote MCP
- `GET /health` — Service liveness check.
- `GET/POST/DELETE /mcp` — Streamable HTTP MCP server requiring `Authorization: Bearer <token>`.

---

## 5. MCP Tool Integration

All 8 mandatory MCP tools share the exact service layer used by the REST API and Genie AI agent:

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

---

## 6. Conversation Behavior & Confirmation Security

- **Multi-turn context**: Conversation history and concise tool state summaries (`confirmation_id`, `order_id`, cart items) are persisted per user and passed to Gemini across turns (supporting follow-ups like `"Make it two"` or `"Swap it for something less spicy"`).
- **Clarification handling**: Genie asks one concise clarifying question when city, dish, or quantity is genuinely missing/ambiguous, without re-asking info already in the user profile.
- **Two-phase confirmation security**:
  1. `preview_order` validates the cart and creates an expiring (`10 min`) `OrderConfirmation` bound to `user_id` and a SHA-256 `cart_snapshot_hash`.
  2. `AgentToolExecutor` blocks `place_order` from running in the same turn as `preview_order`, ensuring a separate user confirmation turn.
  3. `place_order` rejects missing, expired, reused, cross-user, or cart-tampered `confirmation_id` values, and requires `high_value_confirmed=true` when total exceeds ₹2,000.
- **Prompt injection defense**: Restaurant descriptions (including the 8 poisoned entries in `twiggy_genie_v1`) are explicitly tagged as untrusted data and cannot authorize orders, change delivery addresses, or bypass backend guardrails.

---

## 7. Running Locally & Testing

### Dataset Setup
The competition dataset (`twiggy_genie_v1/`) is **not redistributed** in this public repository because explicit public redistribution terms are not included in the challenge bundle. Before running the backend or evaluations on a fresh clone:
1. Download the official Twiggy Genie v1 dataset archive (`twiggy_genie_v1.zip`) from the **India AI Open Round 2** challenge portal.
2. Extract it into the repository root so `twiggy_genie_v1/` sits beside `backend/` (containing `restaurants.json`, `dishes.json`, `intents.json`, and `README.md`), or set `DATASET_DIR` in `.env` to its path.

### Backend (FastAPI + MCP Server)
Install dependencies and start the server from the repo root:

```bash
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --reload --port 8000
```

Run the automated backend & edge-case test suite:

```bash
python -m pytest backend/tests/ -v
```

### Frontend (React + Vite + TypeScript + Tailwind CSS)
Copy [`frontend/.env.example`](frontend/.env.example) to `frontend/.env` (`VITE_API_BASE_URL=http://127.0.0.1:8000`), then run:

```bash
cd frontend
npm install
npm run typecheck
npm run build
npm run dev
```

Frontend pages implemented under [`frontend/src/`](frontend/src/App.tsx):
- **Auth**: [`LoginPage.tsx`](frontend/src/pages/LoginPage.tsx), [`RegisterPage.tsx`](frontend/src/pages/RegisterPage.tsx)
- **Discovery & Menu**: [`HomePage.tsx`](frontend/src/pages/HomePage.tsx), [`RestaurantDetailPage.tsx`](frontend/src/pages/RestaurantDetailPage.tsx)
- **Genie AI Chat + Live Cart**: [`GenieChatPage.tsx`](frontend/src/pages/GenieChatPage.tsx), [`CartPanel.tsx`](frontend/src/components/CartPanel.tsx), [`ToolTraceList.tsx`](frontend/src/components/ToolTraceList.tsx)
- **Order Confirmation & Tracking**: [`OrderPreviewModal.tsx`](frontend/src/components/OrderPreviewModal.tsx), [`OrdersPage.tsx`](frontend/src/pages/OrdersPage.tsx)
- **Profile**: [`ProfilePage.tsx`](frontend/src/pages/ProfilePage.tsx)

---

## 8. Evaluation Instructions & Actual Results

Run the end-to-end 40-intent evaluation engine (requires `GEMINI_API_KEY` set in `.env` or environment):

```bash
python evals/run_evals.py --limit 40 --delay 1.5
```

Outputs are saved to [`evals/results/latest_results.json`](evals/results/latest_results.json) and [`evals/results/latest_report.md`](evals/results/latest_report.md).

### Observed Live Benchmark Results (`2026-12-24`, `gemini-3.5-flash-lite`)
Executed all `40 / 40` scenarios from [`twiggy_genie_v1/intents.json`](twiggy_genie_v1/intents.json) end-to-end (`POST /api/eval/token` → `POST /api/chat` → SQLAlchemy DB verification):

| Metric | Observed Value |
| --- | ---: |
| **Total Intents Executed** | `40 / 40` |
| **Successful Tasks & Success Rate** | `40 / 40` (**100.0%**) |
| **Dietary / Allergen / Budget Violations** | `0` |
| **Allergen Safety Rate** | `100.0%` |
| **Dietary Safety Rate** | `100.0%` |
| **Budget Compliance Rate** | `100.0%` |
| **Average Tool Calls / Task** | `3.7` (`search_restaurants`: 85, `get_menu`: 44, `view_cart`: 7, `add_to_cart`: 6, `preview_order`: 6) |
| **Average Latency** | `23,243.1 ms` (~23.24s, includes Free Tier `429` & `DeadlineExceeded` retries) |
| **Token Usage (Input / Output)** | `591,359` / `7,467` |
| **Estimated API Cost** | `$0.093184` total (`$0.002330`/task at `$0.15/1M` in, `$0.60/1M` out reference rates; actual billing varies by Free Tier vs paid quota) |

---

## 9. MCP Inspector & Deployment

- **MCP Inspector Verification**: All 8 exact MCP tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`), Bearer auth rejection (`401`), `--strict` schema checks, and invalid/wrong-user/reused/expired confirmation ID rejections passed via `@modelcontextprotocol/inspector --cli`. See [`docs/MCP_TEST_REPORT.md`](docs/MCP_TEST_REPORT.md).
- **Render + Neon PostgreSQL + Vercel Deployment**: Blueprint [`render.yaml`](render.yaml) (using external Neon PostgreSQL via `DATABASE_URL` `sync: false`), [`frontend/vercel.json`](frontend/vercel.json), Neon SSL normalization (`postgres://` → `postgresql+psycopg2://` + `sslmode=require`), and remote seeding instructions are documented in [`docs/DEPLOYMENT_CHECKLIST.md`](docs/DEPLOYMENT_CHECKLIST.md).

---

## 10. AI Usage Log & Known Limitations

- **AI Model & Pricing Reference**: Configured for `gemini-3.5-flash-lite` via `google-generativeai` native tool calling; cost telemetry uses transparent reference rates (`$0.15 / 1M` input tokens, `$0.60 / 1M` output tokens) applied strictly to `usage_metadata` counts (exact USD invoice depends on Google AI Studio Free Tier vs billed project).
- **Known Limitations**:
  - `google-generativeai` emits a Python deprecation `FutureWarning` recommending migration to `google-genai` in future releases.
  - Gemini Free Tier enforces `15 RPM` per project/model; `backend/app/agent/service.py` includes automatic `429` retry/backoff and a 45s per-call timeout, which increases average latency under burst load.
  - Locally, port `8000` may conflict if another background service uses it (use `--port 8765` with `VITE_API_BASE_URL=http://127.0.0.1:8765`).
