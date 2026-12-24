"""Genie AI conversational orchestrator powered by Gemini native function calling."""

import json
import logging
import re
import time
from collections.abc import Generator
from typing import Any, Protocol

import google.generativeai as genai
from fastapi import HTTPException, status
from google.api_core.exceptions import DeadlineExceeded, ResourceExhausted, ServiceUnavailable
from google.generativeai import protos
from sqlalchemy.orm import Session

from app.agent.conversation import append_message, build_gemini_history, get_or_create_conversation
from app.agent.prompts import build_system_prompt
from app.agent.schemas import AgentUsageMetrics, ChatResponse
from app.agent.tools import AgentToolExecutor, build_gemini_tools
from app.config import settings
from app.models.user import User
from app.schemas.order import OrderPreviewResponse, OrderResponse
from app.services import cart as cart_service

logger = logging.getLogger(__name__)

# Transparent Gemini 2.5 Flash reference pricing (USD per 1M tokens) for telemetry estimation
INPUT_COST_PER_1M_USD = 0.15
OUTPUT_COST_PER_1M_USD = 0.60
MAX_TOOL_ROUNDS = 8


class ChatSessionProtocol(Protocol):
    """Minimal protocol for a Gemini chat session (enables deterministic testing)."""

    def send_message(self, content: Any) -> Any:
        ...


class ModelClientProtocol(Protocol):
    """Factory protocol returning a Gemini chat session for a given user system prompt."""

    model_name: str

    def start_chat(self, system_instruction: str, history: list[dict]) -> ChatSessionProtocol:
        ...


class GeminiModelClient:
    """Real Google Gemini API client using native FunctionDeclarations."""

    def __init__(self, api_key: str | None = None, model_name: str | None = None) -> None:
        self.api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()
        self.model_name = (model_name if model_name is not None else settings.gemini_model).strip()
        if not self.api_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in environment or .env.",
            )
        genai.configure(api_key=self.api_key)
        self._tools = build_gemini_tools()

    def start_chat(self, system_instruction: str, history: list[dict]) -> ChatSessionProtocol:
        model = genai.GenerativeModel(
            model_name=self.model_name,
            tools=self._tools,
            system_instruction=system_instruction,
            generation_config={"temperature": 0.2},
        )
        return model.start_chat(history=history)


def _extract_function_calls(response: Any) -> list[tuple[str, dict[str, Any]]]:
    """Extract all function_call parts from a Gemini response."""
    calls: list[tuple[str, dict[str, Any]]] = []
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return calls
    content = getattr(candidates[0], "content", None)
    parts = getattr(content, "parts", None) or []
    for part in parts:
        fc = getattr(part, "function_call", None)
        if fc and getattr(fc, "name", None):
            args = dict(fc.args) if getattr(fc, "args", None) else {}
            calls.append((fc.name, _coerce_proto_values(args)))
    return calls


def _coerce_proto_values(obj: Any) -> Any:
    """Recursively convert protobuf MapComposite/RepeatedComposite values into plain Python types."""
    if isinstance(obj, dict) or hasattr(obj, "items"):
        return {k: _coerce_proto_values(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)) or (hasattr(obj, "__iter__") and not isinstance(obj, (str, bytes))):
        return [_coerce_proto_values(v) for v in obj]
    return obj


def _extract_text(response: Any) -> str:
    """Extract visible assistant text from a Gemini response without crashing on tool-only turns."""
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return ""
    content = getattr(candidates[0], "content", None)
    parts = getattr(content, "parts", None) or []
    chunks = [getattr(part, "text", "") for part in parts if getattr(part, "text", None)]
    return "\n".join(chunks).strip()


def _extract_usage(response: Any) -> tuple[int, int]:
    meta = getattr(response, "usage_metadata", None)
    if not meta:
        return 0, 0
    prompt_tokens = int(getattr(meta, "prompt_token_count", 0) or 0)
    completion_tokens = int(getattr(meta, "candidates_token_count", 0) or 0)
    return prompt_tokens, completion_tokens


def _build_function_response_parts(results: list[tuple[str, dict[str, Any]]]) -> list[protos.Part]:
    """Encode tool execution results as native Gemini FunctionResponse parts."""
    parts: list[protos.Part] = []
    for tool_name, payload in results:
        parts.append(
            protos.Part(
                function_response=protos.FunctionResponse(
                    name=tool_name,
                    response=payload,
                )
            )
        )
    return parts


def _send_with_rate_limit_retry(chat: ChatSessionProtocol, payload: Any, max_retries: int = 3) -> Any:
    """Retry transient Gemini 429/503/timeout errors with bounded backoff."""
    for attempt in range(max_retries + 1):
        try:
            try:
                return chat.send_message(payload, request_options={"timeout": 45})
            except TypeError:
                # Scripted test doubles accept send_message(payload) only
                return chat.send_message(payload)
        except ResourceExhausted as exc:
            if attempt >= max_retries:
                raise
            match = re.search(r"retry in (\d+(?:\.\d+)?)s", str(exc), re.IGNORECASE)
            wait_sec = min(65.0, (float(match.group(1)) + 2.0) if match else (15.0 * (attempt + 1)))
            logger.warning("Gemini 429 rate limit hit; waiting %.1fs before retry %d/%d", wait_sec, attempt + 1, max_retries)
            time.sleep(wait_sec)
        except (ServiceUnavailable, DeadlineExceeded) as exc:
            if attempt >= max_retries:
                raise
            wait_sec = 3.0 * (attempt + 1)
            logger.warning("Gemini transient error (%s); retrying in %.1fs", type(exc).__name__, wait_sec)
            time.sleep(wait_sec)


class GenieAgentService:
    """Coordinates multi-turn Gemini tool calling, conversation persistence, and SSE events."""

    def __init__(self, model_client: ModelClientProtocol | None = None) -> None:
        self._injected_client = model_client

    def _get_client(self) -> ModelClientProtocol:
        if self._injected_client is not None:
            return self._injected_client
        return GeminiModelClient()

    def run_turn_events(
        self,
        db: Session,
        user: User,
        message: str,
        conversation_id: str | None = None,
    ) -> Generator[dict[str, Any], None, None]:
        """Execute one conversational turn, yielding live trace events and a final payload."""
        started = time.perf_counter()
        client = self._get_client()

        conversation = get_or_create_conversation(
            db, user, conversation_id=conversation_id, initial_message=message
        )
        history = build_gemini_history(list(conversation.messages))
        append_message(db, conversation, role="user", content=message)

        yield {"event": "conversation", "data": {"conversation_id": conversation.id}}

        executor = AgentToolExecutor(db=db, user=user)
        chat = client.start_chat(system_instruction=build_system_prompt(user), history=history)

        total_prompt_tokens = 0
        total_completion_tokens = 0
        assistant_text = ""

        try:
            response = _send_with_rate_limit_retry(chat, message)
            pt, ct = _extract_usage(response)
            total_prompt_tokens += pt
            total_completion_tokens += ct

            for _round in range(MAX_TOOL_ROUNDS):
                function_calls = _extract_function_calls(response)
                if not function_calls:
                    assistant_text = _extract_text(response)
                    break

                round_results: list[tuple[str, dict[str, Any]]] = []
                for tool_name, tool_args in function_calls:
                    yield {
                        "event": "tool_start",
                        "data": {
                            "tool_name": tool_name,
                            "action_label": f"Running {tool_name}...",
                            "arguments": tool_args,
                        },
                    }
                    result_payload = executor.execute(tool_name, tool_args)
                    latest_trace = executor.traces[-1]
                    yield {"event": "tool_result", "data": latest_trace.model_dump(mode="json")}
                    round_results.append((tool_name, result_payload))

                response = _send_with_rate_limit_retry(chat, _build_function_response_parts(round_results))
                pt, ct = _extract_usage(response)
                total_prompt_tokens += pt
                total_completion_tokens += ct
            else:
                assistant_text = _extract_text(response) or (
                    "I completed the checks above. Please let me know how you would like to proceed."
                )
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Genie agent turn failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"AI model error: {exc}",
            ) from exc

        if not assistant_text:
            assistant_text = "I've updated your request. Let me know what you'd like to do next."

        append_message(
            db,
            conversation,
            role="assistant",
            content=assistant_text,
            tool_calls=executor.traces,
        )

        # Refresh final user-scoped cart state from DB
        cart = cart_service.get_or_create_cart(db, user)
        cart_resp = cart_service.build_cart_response(user, cart)

        preview_resp = (
            OrderPreviewResponse(**executor.latest_preview) if executor.latest_preview else None
        )
        order_resp = OrderResponse(**executor.latest_order) if executor.latest_order else None

        latency_ms = max(1, int((time.perf_counter() - started) * 1000))
        est_cost = round(
            (total_prompt_tokens / 1_000_000) * INPUT_COST_PER_1M_USD
            + (total_completion_tokens / 1_000_000) * OUTPUT_COST_PER_1M_USD,
            6,
        )
        usage = AgentUsageMetrics(
            model=client.model_name,
            prompt_tokens=total_prompt_tokens,
            completion_tokens=total_completion_tokens,
            total_tokens=total_prompt_tokens + total_completion_tokens,
            estimated_cost_usd=est_cost,
            latency_ms=latency_ms,
        )

        final_response = ChatResponse(
            conversation_id=conversation.id,
            message=assistant_text,
            tool_calls=executor.traces,
            cart=cart_resp,
            preview=preview_resp,
            order=order_resp,
            usage=usage,
        )
        yield {"event": "final", "data": json.loads(final_response.model_dump_json())}

    def chat(
        self,
        db: Session,
        user: User,
        message: str,
        conversation_id: str | None = None,
    ) -> ChatResponse:
        """Run one synchronous chat turn and return the structured ChatResponse."""
        final_payload: dict[str, Any] | None = None
        for evt in self.run_turn_events(db=db, user=user, message=message, conversation_id=conversation_id):
            if evt["event"] == "final":
                final_payload = evt["data"]
        if final_payload is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Agent completed without producing a final response.",
            )
        return ChatResponse(**final_payload)
