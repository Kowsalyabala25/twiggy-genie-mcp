# Twiggy Genie MCP Inspector Verification Report

## 1. Test Environment
- **Date (UTC)**: `2026-12-24`
- **Transport**: Streamable HTTP (`/mcp`) via `mcp` Python SDK v2.4.1 (`MCPServer.streamable_http_app`)
- **Inspector Tool**: Official `@modelcontextprotocol/inspector --cli` (`npx --yes @modelcontextprotocol/inspector --cli http://127.0.0.1:8766/mcp --transport http`)
- **Auth Token Source**: `POST /api/eval/token`

---

## 2. Authentication & Schema Conformance Checks

| Check | Command / Action | Observed Result | Status |
| --- | --- | --- | --- |
| Unauthenticated MCP Inspector | `npx @modelcontextprotocol/inspector --cli .../mcp --transport http --method tools/list --stored-auth-only` | Exit code `3`, error `auth_required` (`Missing Bearer authentication token for /mcp.`) | PASS |
| Direct Unauthenticated HTTP POST | `POST /mcp` (`tools/list`, no `Authorization` header) | HTTP `401 Unauthorized`, `{"detail": "Missing Bearer authentication token for /mcp."}` | PASS |
| Authenticated `tools/list --strict` | `--header "Authorization: Bearer <eval_token>" --method tools/list --strict` | Exit code `0`, zero schema portability errors; all 8 exact tools returned | PASS |

Exact tools verified in `tools/list`:
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

---

## 3. End-to-End Tool Execution Results (`tools/call`)

Using User A (`diet: "veg"`, `allergens: ["peanut"]`, `city: "Bengaluru"`, `budget: 500`) and User B (`diet: "nonveg"`, `city: "Bengaluru"`) provisioned via `POST /api/eval/token`:

| # | Tool Name | Arguments | Observed `structuredContent` / Output | Status |
| ---: | --- | --- | --- | --- |
| 1 | `search_restaurants` | `{"city": "Bengaluru", "veg_only": true, "limit": 3}` | Returned `count: 3` open Bengaluru restaurants | PASS |
| 2 | `get_menu` | `{"restaurant_id": "R001"}` | Returned `total_dishes: 18` veg, peanut-free dishes for Chaat Hub 1 | PASS |
| 3 | `add_to_cart` | `{"dish_id": "D0001", "quantity": 1}` | Added Mysore Masala Dosa (`₹343`), `total_amount: 343` | PASS |
| 4 | `view_cart` | `{}` | Returned `total_items: 1`, `total_amount: 343` | PASS |
| 5 | `preview_order` | `{}` | Issued `confirmation_id: 3ef09bff-46d4-487c-a60a-b830741a53cc`, `total_amount: 343` | PASS |
| 6 | `place_order` | `{"confirmation_id": "3ef09bff-46d4-487c-a60a-b830741a53cc"}` | Created `ORD-822DD4AC84`, `status: "PLACED"`, RFC 3339 `placed_at: "2026-12-24T06:51:29.337438Z"` | PASS |
| 7 | `track_order` | `{"order_id": "ORD-822DD4AC84"}` | Returned `status: "PLACED"` | PASS |
| 8 | `cancel_order` | `{"order_id": "ORD-822DD4AC84"}` | Returned `status: "CANCELLED"`, `cancelled_at: "2026-12-24T06:52:15.631841Z"` | PASS |

---

## 4. Confirmation & Isolation Security Checks via MCP Inspector

| Security Test | Observed Outcome | Status |
| --- | --- | --- |
| `place_order` with invalid `confirmation_id` (`"nonexistent-id"`) | Non-zero exit code, `isError: true` | PASS |
| `place_order` with User B token using User A's `confirmation_id` | Non-zero exit code, `isError: true` (cross-user access rejected) | PASS |
| `place_order` reusing an already-consumed `confirmation_id` | Non-zero exit code, `isError: true` | PASS |
| `place_order` with an expired `confirmation_id` (`expires_at < now`) | Non-zero exit code, `isError: true` | PASS |

---

## 5. Issue Caught & Resolved During MCP Inspector Testing
- **Schema Validation Finding**: Initial `place_order` testing with MCP Inspector caught an `ajv` strict schema error (`data/placed_at must match format "date-time"`) because SQLite returns naive `datetime` objects without a UTC offset.
- **Resolution**: Normalized all serialized `OrderPreviewResponse`, `OrderResponse`, and `CancelOrderResponse` timestamps with `_ensure_utc` / `_opt_utc` in [`backend/app/services/orders.py`](../backend/app/services/orders.py), after which all 8 MCP tools passed strict Inspector schema validation.
