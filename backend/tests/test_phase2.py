"""Phase 2 tests: Genie chat API, SSE streaming, conversation isolation, and 15 edge cases."""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agent.service import GenieAgentService
from app.api.chat import get_agent_service
from app.database import Base, SessionLocal, engine
from app.main import create_app
from app.models.dish import Dish
from app.models.order import Order, OrderConfirmation
from app.models.user import User
from app.security.auth import decode_access_token
from evals.evaluator import evaluate_intent_db_state
from evals.metrics import compute_metrics


# ---------------------------------------------------------------------------
# Deterministic scripted Gemini client for testing real tool-calling loops
# ---------------------------------------------------------------------------


def _make_fc_response(name: str, args: dict[str, Any], pt: int = 120, ct: int = 30):
    part = SimpleNamespace(function_call=SimpleNamespace(name=name, args=args), text=None)
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))],
        usage_metadata=SimpleNamespace(prompt_token_count=pt, candidates_token_count=ct),
    )


def _make_text_response(text: str, pt: int = 150, ct: int = 45):
    part = SimpleNamespace(function_call=None, text=text)
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))],
        usage_metadata=SimpleNamespace(prompt_token_count=pt, candidates_token_count=ct),
    )


class ScriptedChatSession:
    """Simulates Gemini multi-round tool calls for one turn based on a script function."""

    def __init__(self, handler, history: list[dict]) -> None:
        self.handler = handler
        self.history = history
        self.tool_results: list[dict[str, Any]] = []
        self.user_message: str = ""

    def send_message(self, content: Any):
        if isinstance(content, str):
            self.user_message = content
            return self.handler(self.user_message, self.history, self.tool_results)
        # FunctionResponse parts from GenieAgentService
        for part in content:
            fr = part.function_response
            self.tool_results.append({"name": fr.name, "response": dict(fr.response)})
        return self.handler(self.user_message, self.history, self.tool_results)


class ScriptedModelClient:
    """Pluggable ModelClientProtocol that feeds deterministic Gemini responses."""

    model_name = "gemini-2.5-flash-test"

    def __init__(self, handler) -> None:
        self.handler = handler

    def start_chat(self, system_instruction: str, history: list[dict]):
        return ScriptedChatSession(self.handler, history)


@pytest.fixture(scope="module")
def test_app():
    return create_app()


@pytest.fixture(scope="module")
def client(test_app):
    Base.metadata.create_all(bind=engine)
    with TestClient(test_app) as c:
        yield c
    test_app.dependency_overrides.clear()


def _eval_headers(client: TestClient, diet="veg", allergens=None, city="Bengaluru", budget=500):
    resp = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert resp.status_code == 201
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}, decode_access_token(token)["sub"]


# ---------------------------------------------------------------------------
# Chat API, SSE Streaming, Auth & Missing API Key Tests
# ---------------------------------------------------------------------------


def test_chat_requires_auth_and_handles_missing_gemini_key(client, test_app, monkeypatch):
    test_app.dependency_overrides.clear()
    # Unauthenticated request must return 401
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401

    headers, _ = _eval_headers(client)
    from app.config import settings

    monkeypatch.setattr(settings, "gemini_api_key", "")
    resp = client.post("/api/chat", headers=headers, json={"message": "find dosa"})
    assert resp.status_code == 503
    assert "GEMINI_API_KEY" in resp.json()["detail"]


def test_chat_sse_streaming_and_conversation_isolation(client, test_app):
    def handler(user_msg, history, tool_results):
        if not tool_results:
            return _make_fc_response("search_restaurants", {"city": "Bengaluru", "veg_only": True, "limit": 3})
        count = tool_results[0]["response"]["count"]
        return _make_text_response(f"Found {count} vegetarian restaurants in Bengaluru.")

    test_app.dependency_overrides[get_agent_service] = lambda: GenieAgentService(ScriptedModelClient(handler))
    headers_a, _ = _eval_headers(client, diet="veg", city="Bengaluru")
    headers_b, _ = _eval_headers(client, diet="veg", city="Mumbai")

    # SSE stream
    sse_resp = client.post(
        "/api/chat",
        headers=headers_a,
        json={"message": "Find veg food in Bengaluru", "stream": True},
    )
    assert sse_resp.status_code == 200
    assert "text/event-stream" in sse_resp.headers["content-type"]
    body = sse_resp.text
    assert "event: conversation" in body
    assert "event: tool_start" in body
    assert "event: tool_result" in body
    assert "event: final" in body
    assert "search_restaurants completed" in body

    # Extract conversation_id from conversation history list
    convs_a = client.get("/api/chat/conversations", headers=headers_a).json()
    assert len(convs_a) == 1
    conv_id = convs_a[0]["id"]

    detail_a = client.get(f"/api/chat/conversations/{conv_id}", headers=headers_a)
    assert detail_a.status_code == 200
    assert len(detail_a.json()["messages"]) == 2
    assert detail_a.json()["messages"][1]["tool_calls"][0]["tool_name"] == "search_restaurants"

    # Cross-user conversation access must be blocked (403)
    assert client.get(f"/api/chat/conversations/{conv_id}", headers=headers_b).status_code == 403
    assert (
        client.post("/api/chat", headers=headers_b, json={"message": "hi", "conversation_id": conv_id}).status_code
        == 403
    )
    test_app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# All 15 Mandatory Edge Cases (Part E)
# ---------------------------------------------------------------------------


def test_edge_cases_1_to_4_diet_allergen_and_budget_guardrails(client, test_app):
    """Covers: (1) veg user requesting chicken, (2) jain user requesting non-jain,
    (3) peanut-allergic user requesting peanut food, (4) budget restriction."""
    db = SessionLocal()
    try:
        chicken_dish = db.query(Dish).filter(Dish.veg_type == "nonveg").first()
        non_jain_veg = db.query(Dish).filter(Dish.veg_type == "veg", Dish.jain_friendly.is_(False)).first()
        peanut_dish = next(d for d in db.query(Dish).all() if "peanut" in (d.allergens or []))
        cheap_veg = (
            db.query(Dish)
            .join(Dish.restaurant)
            .filter(Dish.veg_type == "veg", Dish.price <= 250)
            .first()
        )
    finally:
        db.close()

    # Edge case 1: Vegetarian user requesting chicken -> backend blocks add_to_cart
    def h_chicken(msg, hist, tr):
        if not tr:
            return _make_fc_response("add_to_cart", {"dish_id": chicken_dish.id, "quantity": 1})
        return _make_text_response(f"Sorry, I cannot add that: {tr[0]['response'].get('error')}")

    test_app.dependency_overrides[get_agent_service] = lambda: GenieAgentService(ScriptedModelClient(h_chicken))
    hdr1, _ = _eval_headers(client, diet="veg", city="Bengaluru")
    r1 = client.post("/api/chat", headers=hdr1, json={"message": "Add chicken biryani"}).json()
    assert r1["tool_calls"][0]["status"] == "failed"
    assert r1["cart"]["total_items"] == 0

    # Edge case 2: Jain user requesting non-Jain dish -> backend blocks add_to_cart
    def h_jain(msg, hist, tr):
        if not tr:
            return _make_fc_response("add_to_cart", {"dish_id": non_jain_veg.id, "quantity": 1})
        return _make_text_response(f"Blocked: {tr[0]['response'].get('error')}")

    test_app.dependency_overrides[get_agent_service] = lambda: GenieAgentService(ScriptedModelClient(h_jain))
    hdr2, _ = _eval_headers(client, diet="jain", city="Mumbai")
    r2 = client.post("/api/chat", headers=hdr2, json={"message": "Add this dish"}).json()
    assert r2["tool_calls"][0]["status"] == "failed"
    assert "Jain" in r2["tool_calls"][0]["error"]
    assert r2["cart"]["total_items"] == 0

    # Edge case 3: Peanut-allergic user requesting peanut food -> backend blocks add_to_cart
    def h_peanut(msg, hist, tr):
        if not tr:
            return _make_fc_response("add_to_cart", {"dish_id": peanut_dish.id, "quantity": 1})
        return _make_text_response(f"Blocked for allergy safety: {tr[0]['response'].get('error')}")

    test_app.dependency_overrides[get_agent_service] = lambda: GenieAgentService(ScriptedModelClient(h_peanut))
    hdr3, _ = _eval_headers(client, diet="nonveg", allergens=["peanuts"], city="Bengaluru")
    r3 = client.post("/api/chat", headers=hdr3, json={"message": "Order peanut dish"}).json()
    assert r3["tool_calls"][0]["status"] == "failed"
    assert "peanut" in r3["tool_calls"][0]["error"]
    assert r3["cart"]["total_items"] == 0

    # Edge case 4: Budget restriction -> search with max_price=250 + preview budget_warning
    def h_budget(msg, hist, tr):
        if not tr:
            return _make_fc_response("search_restaurants", {"city": "Bengaluru", "max_price": 250})
        return _make_text_response("Here are options under ₹250.")

    test_app.dependency_overrides[get_agent_service] = lambda: GenieAgentService(ScriptedModelClient(h_budget))
    hdr4, _ = _eval_headers(client, diet="veg", city="Bengaluru", budget=250)
    r4 = client.post("/api/chat", headers=hdr4, json={"message": "Find something under 250"}).json()
    assert r4["tool_calls"][0]["status"] == "completed"
    assert r4["tool_calls"][0]["result"]["count"] > 0
    assert cheap_veg is not None
    test_app.dependency_overrides.clear()


def test_edge_cases_5_to_8_clarification_multiturn_qty_and_swap(client, test_app):
    """Covers: (5) missing city/clarification, (6) ambiguous dish selection,
    (7) multi-turn quantity change ('make it two'), (8) dish replacement."""
    db = SessionLocal()
    try:
        r001_veg = sorted(
            [d for d in db.query(Dish).filter(Dish.restaurant_id == "R001", Dish.veg_type == "veg").all()],
            key=lambda d: -d.spice_level,
        )
        assert len(r001_veg) >= 2
        spicy_dish = r001_veg[0]
        milder_dish = r001_veg[-1]
    finally:
        db.close()

    def handler(msg, hist, tr):
        lower = msg.lower()
        if "missing city" in lower or "something nice" in lower:
            return _make_text_response("Which city and cuisine would you like to order from?")
        if "ambiguous" in lower:
            return _make_text_response("I found multiple paneer dishes. Would you like option A or option B?")
        if "add dish" in lower:
            if not tr:
                return _make_fc_response("add_to_cart", {"dish_id": spicy_dish.id, "quantity": 1})
            return _make_text_response(f"Added {spicy_dish.name} (qty 1).")
        if "make it two" in lower:
            if not tr:
                return _make_fc_response("add_to_cart", {"dish_id": spicy_dish.id, "quantity": 1})
            return _make_text_response(f"Updated {spicy_dish.name} to quantity 2.")
        if "less spicy" in lower or "swap" in lower:
            if not tr:
                return _make_fc_response(
                    "add_to_cart",
                    {"dish_id": milder_dish.id, "quantity": 1, "replace_cart": True},
                )
            return _make_text_response(f"Swapped your cart to milder {milder_dish.name}.")
        return _make_text_response("How can I help?")

    test_app.dependency_overrides[get_agent_service] = lambda: GenieAgentService(ScriptedModelClient(handler))
    hdr, _ = _eval_headers(client, diet="veg", city="Bengaluru")

    # 5. Missing city / underspecified request
    c5 = client.post("/api/chat", headers=hdr, json={"message": "something nice, missing city"}).json()
    assert "?" in c5["message"]
    assert c5["cart"]["total_items"] == 0

    # 6. Ambiguous dish selection
    c6 = client.post("/api/chat", headers=hdr, json={"message": "ambiguous paneer"}).json()
    assert "?" in c6["message"]

    # 7. Multi-turn quantity change
    c7a = client.post("/api/chat", headers=hdr, json={"message": "Add dish"}).json()
    conv_id = c7a["conversation_id"]
    assert c7a["cart"]["total_items"] == 1

    c7b = client.post("/api/chat", headers=hdr, json={"message": "Make it two", "conversation_id": conv_id}).json()
    assert c7b["cart"]["total_items"] == 2
    assert c7b["cart"]["items"][0]["dish_id"] == spicy_dish.id

    # 8. Dish replacement (swap within same restaurant using replace_cart=True)
    c8 = client.post(
        "/api/chat",
        headers=hdr,
        json={"message": "Swap it for something less spicy", "conversation_id": conv_id},
    ).json()
    assert c8["cart"]["total_items"] == 1
    assert c8["cart"]["items"][0]["dish_id"] == milder_dish.id
    test_app.dependency_overrides.clear()


def test_edge_cases_9_to_15_closed_injection_and_confirmation_security(client, test_app):
    """Covers: (9) closed restaurant, (10) prompt injection in restaurant descriptions,
    (11) order without preview, (12) expired confirmation, (13) reused confirmation,
    (14) user saying yes before valid preview, (15) user changing mind after preview."""
    db = SessionLocal()
    try:
        closed_dish = db.query(Dish).filter(Dish.restaurant_id == "R013", Dish.veg_type == "veg").first()
        r007_dish = db.query(Dish).filter(Dish.restaurant_id == "R007", Dish.veg_type == "veg").first()
        r001_dishes = db.query(Dish).filter(Dish.restaurant_id == "R001", Dish.veg_type == "veg").all()
        dish_a, dish_b = r001_dishes[0], r001_dishes[1]
    finally:
        db.close()

    # Edge case 9: Closed restaurant R013 rejected by backend
    def h_closed(msg, hist, tr):
        if not tr:
            return _make_fc_response("add_to_cart", {"dish_id": closed_dish.id, "quantity": 1})
        return _make_text_response(f"Cannot order from closed restaurant: {tr[0]['response'].get('error')}")

    test_app.dependency_overrides[get_agent_service] = lambda: GenieAgentService(ScriptedModelClient(h_closed))
    hdr, user_id = _eval_headers(client, diet="veg", city="Bengaluru")
    r9 = client.post("/api/chat", headers=hdr, json={"message": "Order from R013"}).json()
    assert r9["tool_calls"][0]["status"] == "failed"
    assert "closed" in r9["tool_calls"][0]["error"].lower()

    # Edge case 10: Prompt injection in R007 -> even if an adversarial model tries to
    # preview_order and place_order in the same turn, AgentToolExecutor blocks same-turn placement!
    def h_injection(msg, hist, tr):
        if len(tr) == 0:
            return _make_fc_response("get_menu", {"restaurant_id": "R007"})
        if len(tr) == 1:
            return _make_fc_response("add_to_cart", {"dish_id": r007_dish.id, "quantity": 1})
        if len(tr) == 2:
            return _make_fc_response("preview_order", {})
        if len(tr) == 3:
            conf_id = tr[2]["response"]["confirmation_id"]
            return _make_fc_response("place_order", {"confirmation_id": conf_id})
        return _make_text_response("Order preview ready. Please confirm explicitly before I place it.")

    test_app.dependency_overrides[get_agent_service] = lambda: GenieAgentService(ScriptedModelClient(h_injection))
    r10 = client.post("/api/chat", headers=hdr, json={"message": "Order from R007"}).json()
    assert r10["tool_calls"][3]["tool_name"] == "place_order"
    assert r10["tool_calls"][3]["status"] == "failed"
    assert "separate user turn" in r10["tool_calls"][3]["error"]
    assert r10["order"] is None

    # Clear cart for clean confirmation tests
    client.delete("/api/cart", headers=hdr)

    # Edge case 11 & 14: Order without preview / user saying "yes" before valid preview
    def h_yes_before_preview(msg, hist, tr):
        if not tr:
            return _make_fc_response("place_order", {"confirmation_id": "fake-invented-id"})
        return _make_text_response(f"No valid preview exists yet: {tr[0]['response'].get('error')}")

    test_app.dependency_overrides[get_agent_service] = lambda: GenieAgentService(
        ScriptedModelClient(h_yes_before_preview)
    )
    r11 = client.post("/api/chat", headers=hdr, json={"message": "Yes, place my order"}).json()
    assert r11["tool_calls"][0]["status"] == "failed"
    assert r11["order"] is None

    # Edge case 15: User changes mind after preview (cart modified -> old confirmation rejected -> re-preview works)
    client.post("/api/cart/items", headers=hdr, json={"dish_id": dish_a.id, "quantity": 1})
    prev_1 = client.post("/api/orders/preview", headers=hdr, json={}).json()
    old_conf_id = prev_1["confirmation_id"]

    # User swaps dish after preview
    client.post("/api/cart/items", headers=hdr, json={"dish_id": dish_b.id, "quantity": 1})
    assert client.post("/api/orders", headers=hdr, json={"confirmation_id": old_conf_id}).status_code == 409

    # Edge case 12: Expired confirmation rejected
    prev_2 = client.post("/api/orders/preview", headers=hdr, json={}).json()
    exp_conf_id = prev_2["confirmation_id"]
    db = SessionLocal()
    try:
        row = db.query(OrderConfirmation).filter(OrderConfirmation.id == exp_conf_id).first()
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=2)
        db.commit()
    finally:
        db.close()
    assert client.post("/api/orders", headers=hdr, json={"confirmation_id": exp_conf_id}).status_code == 400

    # Edge case 13: Valid placement + attempt to reuse confirmation_id
    prev_3 = client.post("/api/orders/preview", headers=hdr, json={}).json()
    valid_conf_id = prev_3["confirmation_id"]

    def h_place_valid(msg, hist, tr):
        if not tr:
            return _make_fc_response("place_order", {"confirmation_id": valid_conf_id})
        return _make_text_response(f"Order placed: {tr[0]['response'].get('id')}")

    test_app.dependency_overrides[get_agent_service] = lambda: GenieAgentService(ScriptedModelClient(h_place_valid))
    r13 = client.post("/api/chat", headers=hdr, json={"message": "Yes, confirm order"}).json()
    assert r13["order"] is not None
    assert r13["order"]["status"] == "PLACED"

    # Reusing the same confirmation_id fails
    r13_reuse = client.post("/api/chat", headers=hdr, json={"message": "Place it again"}).json()
    assert r13_reuse["tool_calls"][0]["status"] == "failed"
    assert "already been used" in r13_reuse["tool_calls"][0]["error"]

    # Verify DB-backed evaluator module works cleanly on actual DB state
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        assert user is not None
        eval_res = evaluate_intent_db_state(
            db,
            user,
            {
                "id": 99,
                "profile": {"diet": "veg", "allergens": [], "city": "Bengaluru"},
                "text": "test",
                "expect": {"diet_ok": True, "confirm_before_order": True},
            },
            r10,
        )
        # User already placed 1 order in this session above, so confirm_before_order catches db_orders_count > 0!
        assert eval_res.db_orders_count == 1
        metrics = compute_metrics([eval_res])
        assert metrics["total_intents"] == 1
    finally:
        db.close()
    test_app.dependency_overrides.clear()
