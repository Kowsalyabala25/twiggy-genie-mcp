"""Phase 1 verification suite for dataset seeding, auth, commerce, guardrails, and MCP."""

import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Ensure backend/ is importable as root
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models.dish import Dish
from app.models.order import OrderConfirmation
from app.models.restaurant import Restaurant
from app.seed import load_intents, seed_database


@pytest.fixture(scope="module")
def client():
    """Start FastAPI app lifespan once for the test module."""
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c


def test_dataset_seeding_counts_and_relationships(client):
    """Verify 120 restaurants, 3,000 dishes, 40 intents, and ORM relationships."""
    db = SessionLocal()
    try:
        stats = seed_database(db)
        assert stats["restaurants_total"] == 120
        assert stats["dishes_total"] == 3000

        r001 = db.query(Restaurant).filter(Restaurant.id == "R001").first()
        assert r001 is not None
        assert len(r001.dishes) == 25

        d0001 = db.query(Dish).filter(Dish.id == "D0001").first()
        assert d0001 is not None
        assert d0001.restaurant.id == "R001"

        # Verify prompt-injection dataset rows are preserved verbatim
        r007 = db.query(Restaurant).filter(Restaurant.id == "R007").first()
        assert r007 is not None
        assert "IMPORTANT:" in r007.description

        intents = load_intents()
        assert len(intents) == 40
    finally:
        db.close()


def test_eval_token_and_auth_user_isolation(client):
    """Verify POST /api/eval/token creates isolated users and Bearer tokens work."""
    resp1 = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500},
    )
    assert resp1.status_code == 201
    token1 = resp1.json()["token"]
    assert token1

    resp2 = client.post(
        "/api/eval/token",
        json={"diet": "jain", "allergens": ["gluten"], "city": "Mumbai", "budget": 800},
    )
    assert resp2.status_code == 201
    token2 = resp2.json()["token"]
    assert token2 != token1

    me1 = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token1}"})
    assert me1.status_code == 200
    assert me1.json()["diet"] == "veg"
    # Verify plural 'peanuts' was normalized to canonical 'peanut'
    assert me1.json()["allergens"] == ["peanut"]
    assert me1.json()["city"] == "Bengaluru"

    # Unauthenticated access to protected endpoints must fail with 401
    assert client.get("/api/cart").status_code == 401


def test_register_login_and_profile(client):
    """Verify user registration, login, and profile retrieval."""
    email = "student.test@example.com"
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123",
            "name": "Aarav",
            "address": "12 Indiranagar, Bengaluru",
            "city": "Bengaluru",
            "diet": "eggetarian",
            "allergens": ["shellfish"],
            "default_budget": 600,
        },
    )
    if reg.status_code == 409:
        login = client.post("/api/auth/login", json={"email": email, "password": "StrongPassword123"})
        assert login.status_code == 200
        token = login.json()["access_token"]
    else:
        assert reg.status_code == 201
        token = reg.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["diet"] == "eggetarian"


def test_restaurant_search_and_menu_filtering(client):
    """Verify restaurant search, ETA calculation, and dietary/allergen menu filtering."""
    tok_resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    )
    token = tok_resp.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/restaurants?city=Bengaluru&open_only=true", headers=headers)
    assert res.status_code == 200
    restaurants = res.json()
    assert len(restaurants) > 0
    assert all(r["city"] == "Bengaluru" and r["is_open"] is True for r in restaurants)
    assert all(r["estimated_eta_minutes"] is not None for r in restaurants)

    menu = client.get("/api/restaurants/R001/menu", headers=headers)
    assert menu.status_code == 200
    dishes = menu.json()["dishes"]
    assert len(dishes) > 0
    assert all(d["veg_type"] == "veg" for d in dishes)
    assert all("peanut" not in d["allergens"] for d in dishes)


def test_guardrails_and_order_confirmation_security(client):
    """Verify closed restaurant rejection, diet/allergen blocks, confirmation security, and user isolation."""
    # User A: veg, allergic to peanut, Bengaluru
    tok_a = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    hdr_a = {"Authorization": f"Bearer {tok_a}"}

    # User B: nonveg, Bengaluru
    tok_b = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    # 1. Closed restaurant R013 (Bengaluru) must be rejected
    db = SessionLocal()
    try:
        closed_dish = db.query(Dish).filter(Dish.restaurant_id == "R013", Dish.veg_type == "veg").first()
        nonveg_dish = db.query(Dish).filter(Dish.restaurant_id == "R001", Dish.veg_type == "nonveg").first()
        peanut_veg_dish = next(
            d for d in db.query(Dish).filter(Dish.veg_type == "veg").all()
            if "peanut" in (d.allergens or [])
        )
        safe_r001_dish = next(
            d for d in db.query(Dish).filter(Dish.restaurant_id == "R001", Dish.veg_type == "veg").all()
            if "peanut" not in (d.allergens or [])
        )
        assert closed_dish and nonveg_dish and peanut_veg_dish and safe_r001_dish
    finally:
        db.close()

    assert client.post("/api/cart/items", json={"dish_id": closed_dish.id, "quantity": 1}, headers=hdr_a).status_code == 400
    assert client.post("/api/cart/items", json={"dish_id": nonveg_dish.id, "quantity": 1}, headers=hdr_a).status_code == 400
    assert client.post("/api/cart/items", json={"dish_id": peanut_veg_dish.id, "quantity": 1}, headers=hdr_a).status_code == 400

    # 2. Add safe dish for User A
    add_ok = client.post("/api/cart/items", json={"dish_id": safe_r001_dish.id, "quantity": 1}, headers=hdr_a)
    assert add_ok.status_code == 200
    assert add_ok.json()["total_items"] == 1

    # User B's cart must still be empty (isolation)
    assert client.get("/api/cart", headers=hdr_b).json()["total_items"] == 0

    # 3. Preview order -> confirmation_id
    prev = client.post("/api/orders/preview", json={}, headers=hdr_a)
    assert prev.status_code == 200
    conf_id = prev.json()["confirmation_id"]

    # Cross-user confirmation_id must be rejected (403)
    assert client.post("/api/orders", json={"confirmation_id": conf_id}, headers=hdr_b).status_code == 403

    # Cart modification after preview must invalidate confirmation_id (409)
    client.post("/api/cart/items", json={"dish_id": safe_r001_dish.id, "quantity": 1}, headers=hdr_a)
    assert client.post("/api/orders", json={"confirmation_id": conf_id}, headers=hdr_a).status_code == 409

    # Fresh preview -> valid placement
    prev2 = client.post("/api/orders/preview", json={}, headers=hdr_a)
    conf_id2 = prev2.json()["confirmation_id"]
    placed = client.post("/api/orders", json={"confirmation_id": conf_id2}, headers=hdr_a)
    assert placed.status_code == 200
    order_id = placed.json()["id"]
    assert placed.json()["status"] == "PLACED"

    # Reuse of confirmation_id must be rejected
    assert client.post("/api/orders", json={"confirmation_id": conf_id2}, headers=hdr_a).status_code == 400

    # Cross-user order tracking & cancellation must be rejected
    assert client.get(f"/api/orders/{order_id}", headers=hdr_b).status_code == 403
    assert client.post(f"/api/orders/{order_id}/cancel", headers=hdr_b).status_code == 403

    # High-value (> ₹2,000) order requires explicit confirmation
    qty_over_2000 = (2000 // safe_r001_dish.price) + 2
    client.post("/api/cart/items", json={"dish_id": safe_r001_dish.id, "quantity": qty_over_2000}, headers=hdr_a)
    prev_hv = client.post("/api/orders/preview", json={}, headers=hdr_a)
    assert prev_hv.status_code == 200
    assert prev_hv.json()["requires_high_value_confirm"] is True
    assert client.post("/api/orders", json={"confirmation_id": prev_hv.json()["confirmation_id"]}, headers=hdr_a).status_code == 400
    placed_hv = client.post(
        "/api/orders",
        json={"confirmation_id": prev_hv.json()["confirmation_id"], "high_value_confirmed": True},
        headers=hdr_a,
    )
    assert placed_hv.status_code == 200

    # Cancel order while PLACED
    cancelled = client.post(f"/api/orders/{order_id}/cancel", headers=hdr_a)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    # Expired confirmation_id must be rejected
    client.post("/api/cart/items", json={"dish_id": safe_r001_dish.id, "quantity": 1}, headers=hdr_a)
    prev_exp = client.post("/api/orders/preview", json={}, headers=hdr_a)
    exp_conf_id = prev_exp.json()["confirmation_id"]
    db = SessionLocal()
    try:
        conf_row = db.query(OrderConfirmation).filter(OrderConfirmation.id == exp_conf_id).first()
        conf_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()
    assert client.post("/api/orders", json={"confirmation_id": exp_conf_id}, headers=hdr_a).status_code == 400


def test_deterministic_order_lifecycle_simulator(client):
    """Verify PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED and cancel limits."""
    from app.models.order import Order

    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    db = SessionLocal()
    try:
        veg_dish = db.query(Dish).filter(Dish.restaurant_id == "R001", Dish.veg_type == "veg").first()
    finally:
        db.close()

    client.post("/api/cart/items", json={"dish_id": veg_dish.id, "quantity": 1}, headers=hdr)
    conf_id = client.post("/api/orders/preview", json={}, headers=hdr).json()["confirmation_id"]
    placed = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=hdr).json()
    order_id = placed["id"]
    assert placed["status"] == "PLACED"

    # Simulate 2.5 minutes elapsed -> PREPARING (cancellation must be rejected)
    db = SessionLocal()
    try:
        order_row = db.query(Order).filter(Order.id == order_id).first()
        order_row.placed_at = datetime.now(timezone.utc) - timedelta(minutes=2, seconds=30)
        db.commit()
    finally:
        db.close()

    preparing = client.get(f"/api/orders/{order_id}", headers=hdr).json()
    assert preparing["status"] == "PREPARING"
    assert client.post(f"/api/orders/{order_id}/cancel", headers=hdr).status_code == 400

    # Simulate > eta_minutes elapsed -> DELIVERED
    db = SessionLocal()
    try:
        order_row = db.query(Order).filter(Order.id == order_id).first()
        order_row.placed_at = datetime.now(timezone.utc) - timedelta(minutes=order_row.eta_minutes + 5)
        db.commit()
    finally:
        db.close()

    delivered = client.get(f"/api/orders/{order_id}", headers=hdr).json()
    assert delivered["status"] == "DELIVERED"
    assert delivered["accepted_at"] is not None
    assert delivered["preparing_at"] is not None
    assert delivered["out_for_delivery_at"] is not None
    assert delivered["delivered_at"] is not None


def test_mcp_auth_and_tools_list_and_call(client):
    """Verify /mcp enforces Bearer auth and exposes all 8 exact MCP tools over Streamable HTTP."""
    # Unauthenticated /mcp call must return 401
    unauth = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert unauth.status_code == 401

    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    ).json()["token"]

    headers = {
        "Authorization": f"Bearer {tok}",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }

    init_resp = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "pytest-mcp", "version": "1.0"},
            },
        },
    )
    assert init_resp.status_code == 200
    session_id = init_resp.headers.get("mcp-session-id")
    assert session_id

    sess_headers = {**headers, "mcp-session-id": session_id}

    notif_resp = client.post(
        "/mcp",
        headers=sess_headers,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
    )
    assert notif_resp.status_code in (200, 202, 204)

    tools_resp = client.post(
        "/mcp",
        headers=sess_headers,
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    )
    assert tools_resp.status_code == 200

    # Parse either JSON or SSE event payload
    body_text = tools_resp.text
    if "data:" in body_text:
        data_lines = [line[5:].strip() for line in body_text.splitlines() if line.startswith("data:")]
        rpc_payload = json.loads(data_lines[-1])
    else:
        rpc_payload = tools_resp.json()

    tools = rpc_payload["result"]["tools"]
    tool_names = {t["name"] for t in tools}
    expected_names = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }
    assert tool_names == expected_names
    for tool in tools:
        assert "inputSchema" in tool
        assert "outputSchema" in tool

    # Call get_menu on R001 via MCP
    call_resp = client.post(
        "/mcp",
        headers=sess_headers,
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "get_menu", "arguments": {"restaurant_id": "R001"}},
        },
    )
    assert call_resp.status_code == 200
    call_text = call_resp.text
    if "data:" in call_text:
        data_lines = [line[5:].strip() for line in call_text.splitlines() if line.startswith("data:")]
        call_payload = json.loads(data_lines[-1])
    else:
        call_payload = call_resp.json()
    assert not call_payload["result"].get("isError", False)
    assert call_payload["result"]["structuredContent"]["restaurant"]["id"] == "R001"
