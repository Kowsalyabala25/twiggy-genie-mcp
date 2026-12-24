"""Pydantic schemas for Genie AI chat, tool execution traces, and conversation history."""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field

from app.schemas.cart import CartResponse
from app.schemas.order import OrderPreviewResponse, OrderResponse


class ToolTraceItem(BaseModel):
    """Execution record for one real backend/MCP tool invocation."""

    tool_name: str
    status: str  # "completed" | "failed"
    action_label: str
    result_label: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] | None = None
    error: str | None = None
    duration_ms: int = 0


class AgentUsageMetrics(BaseModel):
    """Latency and token/cost telemetry for a single agent turn."""

    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    latency_ms: int = 0


class ChatRequest(BaseModel):
    """Request body for POST /api/chat."""

    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=64)
    stream: bool = False


class ChatResponse(BaseModel):
    """Structured response from POST /api/chat."""

    conversation_id: str
    message: str
    tool_calls: list[ToolTraceItem] = Field(default_factory=list)
    cart: CartResponse | None = None
    preview: OrderPreviewResponse | None = None
    order: OrderResponse | None = None
    usage: AgentUsageMetrics | None = None


class ConversationMessageResponse(BaseModel):
    """Serialized conversation message for history inspection."""

    id: str
    role: str
    content: str
    tool_calls: list[ToolTraceItem] = Field(default_factory=list)
    created_at: datetime


class ConversationSummaryResponse(BaseModel):
    """Summary of a user's conversation thread."""

    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ConversationDetailResponse(BaseModel):
    """Full conversation history owned by the authenticated user."""

    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[ConversationMessageResponse] = Field(default_factory=list)
