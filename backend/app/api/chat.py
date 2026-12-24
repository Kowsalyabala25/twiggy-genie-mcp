"""Authenticated Genie AI chat API supporting JSON and SSE streaming responses."""

import json
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agent.conversation import get_conversation_detail, list_user_conversations
from app.agent.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationDetailResponse,
    ConversationSummaryResponse,
)
from app.agent.service import GenieAgentService
from app.database import get_db
from app.models.user import User
from app.security.auth import get_current_user

router = APIRouter(prefix="/api/chat", tags=["Genie Chat"])


def get_agent_service() -> GenieAgentService:
    """FastAPI dependency returning the GenieAgentService (overridable in tests)."""
    return GenieAgentService()


def _format_sse(event_name: str, data: dict) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("", response_model=ChatResponse)
def chat_with_genie(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    agent: GenieAgentService = Depends(get_agent_service),
):
    """Send a natural-language message to Genie AI.

    Supports both standard JSON (`ChatResponse`) and Server-Sent Events (`stream=true`
    or `Accept: text/event-stream`) with live tool execution traces.
    """
    wants_stream = payload.stream or "text/event-stream" in request.headers.get("accept", "").lower()

    if not wants_stream:
        return agent.chat(
            db=db,
            user=current_user,
            message=payload.message,
            conversation_id=payload.conversation_id,
        )

    # Validate model client & conversation ownership before opening SSE stream
    agent._get_client()
    from app.agent.conversation import get_or_create_conversation

    if payload.conversation_id:
        get_or_create_conversation(db, current_user, conversation_id=payload.conversation_id)

    def event_stream() -> Iterator[str]:
        try:
            for evt in agent.run_turn_events(
                db=db,
                user=current_user,
                message=payload.message,
                conversation_id=payload.conversation_id,
            ):
                yield _format_sse(evt["event"], evt["data"])
        except HTTPException as exc:
            yield _format_sse("error", {"status_code": exc.status_code, "detail": exc.detail})
        except Exception as exc:
            yield _format_sse("error", {"status_code": 500, "detail": str(exc)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/conversations", response_model=list[ConversationSummaryResponse])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationSummaryResponse]:
    """List all chat conversations owned by the authenticated user."""
    return list_user_conversations(db, current_user)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    """Retrieve one user-owned conversation including message history and tool traces."""
    return get_conversation_detail(db, current_user, conversation_id)
