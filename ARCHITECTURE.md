# Twiggy Genie – System Architecture

## 1. High-Level Overview

Twiggy Genie is a full-stack AI-powered food ordering platform composed of three layers:
1. **Twiggy Commerce API (FastAPI + SQLAlchemy)**: Authoritative REST API managing users, restaurants, dishes, dietary/allergen guardrails, shopping carts, two-phase order confirmation tokens, and deterministic order lifecycle progression.
2. **Remote MCP Server (Official Python MCP SDK – Streamable HTTP)**: Exposed at `/mcp` (`GET`/`POST`/`DELETE`) inside the FastAPI ASGI app, authenticated per-request via Bearer tokens, providing the 8 required MCP tools backed directly by the same service layer and database.
3. **Genie AI Web Application (React + Vite + TypeScript + Tailwind CSS)**: Conversational ordering interface powered by Gemini SSE function calling, live cart drawer/panel, two-phase confirmation modal, restaurant explorer, and order tracker.

```
┌──────────────────────────────────┐      ┌──────────────────────────────────┐
│   External MCP Client /          │      │   Genie Web App (Phase 2)        │
│   MCP Inspector                  │      │   React + Vite + Tailwind        │
└────────────────┬─────────────────┘      └────────────────┬─────────────────┘
                 │ Streamable HTTP (/mcp)                  │ REST (/api/*)
                 │ Authorization: Bearer <token>           │ Authorization: Bearer <token>
                 ▼                                         ▼
┌────────────────────────────────────────────────────────────────────────────┐
│                        FastAPI Application (backend/app)                   │
│                                                                            │
│  ┌──────────────────────┐  ┌──────────────────────┐  ┌──────────────────┐  │
│  │ Auth & Security      │  │ REST Commerce API    │  │ MCP Server       │  │
│  │ - PBKDF2/bcrypt hash │  │ - /api/auth/*        │  │ - /mcp           │  │
│  │ - Bearer tokens (JWT)│  │ - /api/eval/token    │  │ - 8 typed tools  │  │
│  │ - User isolation     │  │ - /api/restaurants/* │  │ - Bearer auth    │  │
│  └──────────┬───────────┘  │ - /api/cart/*        │  └────────┬─────────┘  │
│             │              │ - /api/orders/*      │           │            │
│             │              └──────────┬───────────┘           │            │
│             └─────────────────────────┼───────────────────────┘            │
│                                       ▼                                    │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │ Domain Services & Mandatory Guardrails (backend/app/services)        │  │
│  │ - Dietary filter (veg / jain / eggetarian / nonveg)                  │  │
│  │ - Allergen blocking (normalized canonical tokens)                    │  │
│  │ - Closed restaurant rejection & single-restaurant cart validation    │  │
│  │ - Haversine ETA calculation (prep_minutes + distance travel time)    │  │
│  │ - Expiring OrderConfirmationToken + ₹2,000 high-value re-confirm     │  │
│  │ - Order lifecycle simulator (PLACED → ... → DELIVERED)               │  │
│  └────────────────────────────────────┬─────────────────────────────────┘  │
│                                       ▼                                    │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │ SQLAlchemy ORM (PostgreSQL in production / SQLite locally)           │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Backend Module Layout

```
backend/
├── requirements.txt
├── .env.example
└── app/
    ├── __init__.py
    ├── config.py          # Settings loaded from environment variables
    ├── database.py        # SQLAlchemy engine, SessionLocal, Base, get_db
    ├── main.py            # FastAPI app, startup seeding, /health, router + MCP mount
    ├── seed.py            # Idempotent loader for twiggy_genie_v1 JSON files
    ├── models/            # SQLAlchemy ORM models
    │   ├── user.py        # User profile (diet, allergens, city, lat/lng, budget)
    │   ├── restaurant.py  # Restaurant (preserves R001–R120 IDs)
    │   ├── dish.py        # Dish (preserves D0001–D3000 IDs)
    │   ├── cart.py        # Cart & CartItem (one active cart per user)
    │   └── order.py       # OrderConfirmation, Order, OrderItem
    ├── schemas/           # Pydantic v2 request/response & MCP output schemas
    ├── security/          # Password hashing, JWT Bearer auth, input normalization
    ├── services/          # Business logic, guardrails, ETA, order simulator
    ├── api/               # FastAPI route handlers (/api/auth, /api/eval, /api/restaurants, /api/cart, /api/orders)
    ├── mcp/               # Streamable HTTP MCP server & 8 MCP tool definitions
    └── agent/             # Genie AI Gemini function-calling agent & conversation context
        ├── prompts.py     # System prompt with authoritative profile & anti-injection rules
        ├── schemas.py     # ChatRequest, ChatResponse, ToolTraceItem, usage schemas
        ├── tools.py       # AgentToolExecutor wrapping the 8 real commerce services
        ├── conversation.py# User-scoped Conversation & ConversationMessage persistence
        └── service.py     # GenieAgentService loop + SSE event generator
```

---

## 3. Database Compatibility & Production Deployment (Render + Vercel)

- Uses SQLAlchemy 2.0 ORM with standard column types (`String`, `Integer`, `Float`, `Boolean`, `DateTime`, `Text`, and `JSON`) that work identically on SQLite (`sqlite:///./twiggy_genie.db`) and PostgreSQL.
- [`backend/app/database.py`](backend/app/database.py) normalizes `postgres://` and `postgresql://` connection strings (e.g., Neon PostgreSQL) to `postgresql+psycopg2://`, enforces `sslmode=require` for non-local hosts when absent, and sets `pool_recycle=300` with `pool_pre_ping=True` for serverless cold-wake resilience.
- Startup lifespan creates tables idempotently and verifies seeded counts (`120` restaurants, `3,000` dishes) before requiring local dataset files, so pre-seeded Neon PostgreSQL databases boot cleanly on Render even when `twiggy_genie_v1/` is not committed to GitHub (`PYTHONPATH=backend python -m app.seed`).
- CORS exposes `mcp-session-id` (`expose_headers=["mcp-session-id"]`) for remote browser-based MCP Inspector sessions.
- Preserves original string primary keys:
  - `restaurants.id`: `String(16)` (`R001` – `R120`)
  - `dishes.id`: `String(16)` (`D0001` – `D3000`)
- User, Cart, CartItem, OrderConfirmation, Order, OrderItem, Conversation, and ConversationMessage use UUID/prefixed string primary keys (`String(36)`).

---

## 4. Core Security & Guardrail Flows

### 4.1 Authentication & User Isolation
- Passwords hashed with `bcrypt` via `passlib`.
- Signed JWT Bearer tokens (`HS256`) carry `sub` (user ID) and `jti`.
- Every REST endpoint (except registration, login, eval token, health, and public restaurant browsing) and every `/mcp` request requires a valid Bearer token and scopes all cart/order/confirmation queries by `user_id`.
- `POST /api/eval/token` provisions a fresh isolated evaluation user with the supplied `diet`, normalized `allergens`, `city` (mapped to default city coordinates), and `budget`, returning a working Bearer token.

### 4.2 Two-Phase Order Confirmation Security
1. **Preview (`preview_order` / `POST /api/orders/preview`)**:
   - Validates non-empty cart, open restaurant, dietary compatibility, allergen safety, and budget warnings.
   - Computes a SHA-256 `cart_snapshot_hash` over `(restaurant_id, sorted[(dish_id, quantity, unit_price)], total_amount)`.
   - Requires an explicit high-value acknowledgment flag (`confirm_high_value=true` when `total > 2000` INR) before final placement.
   - Persists an `OrderConfirmation` record with `id` (confirmation UUID), `user_id`, `cart_snapshot_hash`, `total_amount`, `requires_high_value_confirm`, `expires_at` (`now + 10 minutes`), and `used_at = None`.
2. **Place (`place_order` / `POST /api/orders`)**:
   - Validates `confirmation_id` exists, belongs to `current_user.id`, is unused (`used_at IS NULL`), and is not expired.
   - Recomputes the current cart's `cart_snapshot_hash` and rejects if the cart was modified after preview.
   - Re-verifies restaurant `is_open`, dietary rules, allergen safety, and high-value confirmation (`total > 2000` requires `high_value_confirmed=True`).
   - Atomically marks `used_at`, creates `Order` + `OrderItem` rows, clears the user's cart, and initializes the deterministic order status timeline.

### 4.4 Genie AI Agent-to-Tool Execution Flow (`POST /api/chat`)
1. **Authentication & Conversation Context**: `POST /api/chat` authenticates the Bearer token via `get_current_user`, loads or creates a user-owned `Conversation` (`backend/app/models/conversation.py`), and converts recent turns + concise tool summaries (`confirmation_id`, `order_id`, cart items) into Gemini history.
2. **Authoritative System Prompt (`backend/app/agent/prompts.py`)**: Binds the model to the authenticated user's `diet`, `allergens`, `city`, `address`, and `default_budget`, and instructs it to treat all catalogue descriptions as untrusted data.
3. **Gemini Native Function-Calling Loop (`backend/app/agent/service.py`)**:
   - Sends user message + `FunctionDeclaration` schemas for the 8 tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).
   - When Gemini emits `function_call` parts, `AgentToolExecutor` (`backend/app/agent/tools.py`) executes the **exact same backend services** (`catalog`, `cart`, `orders`) used by the REST API and `/mcp` server.
   - Emits live `ToolTraceItem` events (`tool_start`, `tool_result`, `final`) when `stream=true` or `Accept: text/event-stream` is requested.
4. **Same-Turn Confirmation Defense**: `AgentToolExecutor` tracks `confirmation_id`s created during the current turn and blocks `place_order` if called in the same turn as `preview_order`, guaranteeing at least one separate explicit user confirmation turn even under adversarial prompt injection.
5. **Untrusted Data Tagging**: `search_restaurants` and `get_menu` tool outputs include explicit `_untrusted_data_notice` annotations alongside verbatim dataset descriptions.

### 4.5 Frontend-to-Agent-to-Tool Flow (`frontend/src/`)
1. **Centralized API Client (`frontend/src/services/api.ts`)**: Attaches `Authorization: Bearer <token>` from `localStorage`, parses FastAPI `{ detail }` errors, and handles HTTP `401` by triggering global logout + session-expiry notice in `AuthContext`.
2. **Explore & Menu (`HomePage`, `RestaurantDetailPage`)**: Queries `/api/restaurants` and `/api/restaurants/{id}/menu`, renders catalogue descriptions strictly as plain inert text, marks restricted dishes visually, and relies on backend `/api/cart/items` as final authority.
3. **Genie Streaming Chat (`GenieChatPage`, `streamChat`)**: Sends `POST /api/chat` with `Accept: text/event-stream`, parses chunked SSE events (`conversation`, `tool_start`, `tool_result`, `final`, `error`), updates `ToolTraceList` live without losing history on errors, and syncs `CartContext` from `final.cart`.
4. **Two-Phase Order Confirmation (`CartPanel`, `OrderPreviewModal`)**: `Preview & Place Order` calls `POST /api/orders/preview` to obtain an expiring `confirmation_id` and authoritative totals; `Confirm & Place Order` (gated by an explicit checkbox if total > ₹2,000) calls `POST /api/orders` and redirects to `OrdersPage` (`GET /api/orders` with 10s live polling).

### 4.3 Delivery ETA & Deterministic Order Status Simulator
- **City Coordinates & Haversine Distance**: Users without explicit coordinates receive their city's center coordinates; distance $d$ (km) between restaurant `(lat, lng)` and user `(lat, lng)` is computed with the Haversine formula.
- **ETA**: `max(dish.prep_minutes) + max(5, round(distance_km * 4))` minutes (representing preparation plus ~15 km/h urban delivery speed).
- **Order Status Progression**: Orders transition deterministically based on elapsed time since `placed_at` (with an optional simulation speed multiplier or scheduled step timestamps stored on the order):
  - `PLACED` (0–1 min) → `ACCEPTED` (1–3 min) → `PREPARING` (3–`prep_minutes`) → `OUT_FOR_DELIVERY` (`prep_minutes`–`eta_minutes`) → `DELIVERED` (`>= eta_minutes`).
  - `CANCELLED` is permitted while status is `PLACED` or `ACCEPTED`.
