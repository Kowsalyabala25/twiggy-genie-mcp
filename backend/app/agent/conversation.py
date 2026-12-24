"""User-scoped conversation persistence and history loading."""

from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.agent.schemas import (
    ConversationDetailResponse,
    ConversationMessageResponse,
    ConversationSummaryResponse,
    ToolTraceItem,
)
from app.models.conversation import Conversation, ConversationMessage
from app.models.user import User


def get_or_create_conversation(
    db: Session,
    user: User,
    conversation_id: str | None = None,
    initial_message: str | None = None,
) -> Conversation:
    """Fetch an existing user-owned conversation or create a fresh one."""
    if conversation_id:
        conv = (
            db.query(Conversation)
            .options(joinedload(Conversation.messages))
            .filter(Conversation.id == conversation_id)
            .first()
        )
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conversation '{conversation_id}' not found.",
            )
        if conv.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this conversation.",
            )
        return conv

    title = (initial_message or "New Order Chat").strip()[:80] or "New Order Chat"
    conv = Conversation(user_id=user.id, title=title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def append_message(
    db: Session,
    conversation: Conversation,
    role: str,
    content: str,
    tool_calls: list[ToolTraceItem] | None = None,
) -> ConversationMessage:
    """Persist a user or assistant message along with real tool execution traces."""
    msg = ConversationMessage(
        conversation_id=conversation.id,
        role=role,
        content=content,
        tool_calls=[t.model_dump(mode="json") for t in (tool_calls or [])],
    )
    conversation.updated_at = datetime.now(timezone.utc)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def build_gemini_history(messages: list[ConversationMessage], max_turns: int = 20) -> list[dict]:
    """Convert stored user/assistant messages into Gemini content history.

    Includes concise tool-call summaries for prior assistant turns so Gemini remembers
    confirmation_ids, dish_ids, restaurant_ids, and order_ids across turns without
    inflating token counts.
    """
    recent = messages[-max_turns:] if len(messages) > max_turns else messages
    history: list[dict] = []
    for m in recent:
        role = "user" if m.role == "user" else "model"
        text = m.content
        if role == "model" and m.tool_calls:
            # Surface key identifiers from prior real tool outputs (e.g., confirmation_id, order_id)
            tool_notes: list[str] = []
            for tc in m.tool_calls:
                name = tc.get("tool_name", "")
                res = tc.get("result") or {}
                if name == "preview_order" and res.get("confirmation_id"):
                    tool_notes.append(
                        f"[System tool record: preview_order returned confirmation_id={res['confirmation_id']}, "
                        f"total_amount={res.get('total_amount')}, requires_high_value_confirm={res.get('requires_high_value_confirm')}]"
                    )
                elif name == "place_order" and res.get("id"):
                    tool_notes.append(f"[System tool record: place_order created order_id={res['id']}]")
                elif name == "get_menu" and res.get("restaurant"):
                    rest = res["restaurant"]
                    dishes = res.get("dishes", [])[:5]
                    dish_summary = ", ".join(f"{d.get('id')}:{d.get('name')}(₹{d.get('price')})" for d in dishes)
                    tool_notes.append(
                        f"[System tool record: get_menu {rest.get('id')} ({rest.get('name')}) top dishes: {dish_summary}]"
                    )
                elif name == "add_to_cart" and res.get("items"):
                    items_s = ", ".join(
                        f"{i.get('dish_id')}:{i.get('dish_name')}x{i.get('quantity')}" for i in res.get("items", [])
                    )
                    tool_notes.append(f"[System tool record: cart now has {items_s}, total=₹{res.get('total_amount')}]")
            if tool_notes:
                text = text + "\n" + "\n".join(tool_notes)
        history.append({"role": role, "parts": [text]})
    return history


def list_user_conversations(db: Session, user: User) -> list[ConversationSummaryResponse]:
    """List all conversations owned by the authenticated user."""
    convs = (
        db.query(Conversation)
        .options(joinedload(Conversation.messages))
        .filter(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return [
        ConversationSummaryResponse(
            id=c.id,
            title=c.title,
            created_at=c.created_at,
            updated_at=c.updated_at,
            message_count=len(c.messages),
        )
        for c in convs
    ]


def get_conversation_detail(db: Session, user: User, conversation_id: str) -> ConversationDetailResponse:
    """Return full history for one user-owned conversation."""
    conv = get_or_create_conversation(db, user, conversation_id=conversation_id)
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[
            ConversationMessageResponse(
                id=m.id,
                role=m.role,
                content=m.content,
                tool_calls=[ToolTraceItem(**tc) for tc in (m.tool_calls or [])],
                created_at=m.created_at,
            )
            for m in conv.messages
        ],
    )
