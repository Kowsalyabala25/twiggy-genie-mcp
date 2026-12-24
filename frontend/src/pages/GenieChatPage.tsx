import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardList,
  Compass,
  History,
  MessageSquarePlus,
  Send,
  ShieldCheck,
  Sparkles,
  User as UserIcon,
} from "lucide-react";
import { CartPanel } from "../components/CartPanel";
import type { AppRoute } from "../components/Navbar";
import { ToolTraceList } from "../components/ToolTraceList";
import { GENIE_SUGGESTED_PROMPTS, GENIE_WELCOME_MESSAGE } from "../constants/options";
import { useCart } from "../context/CartContext";
import { api, ApiError, streamChat } from "../services/api";
import type {
  ConversationSummary,
  OrderPreviewResponse,
  OrderResponse,
  ToolTraceItem,
} from "../types/api";

function renderInlineFormattedText(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

interface UiMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_calls: ToolTraceItem[];
  preview?: OrderPreviewResponse | null;
  order?: OrderResponse | null;
}

interface GenieChatPageProps {
  onNavigate: (route: AppRoute) => void;
  onOpenPreviewModal: (preview: OrderPreviewResponse) => void;
  initialPrompt?: string | null;
  onConsumeInitialPrompt?: () => void;
}

export function GenieChatPage({
  onNavigate,
  onOpenPreviewModal,
  initialPrompt,
  onConsumeInitialPrompt,
}: GenieChatPageProps) {
  const { cart, setCartDirect, refreshCart } = useCart();
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mobileTab, setMobileTab] = useState<"chat" | "cart" | "history">("chat");
  const [previewBusy, setPreviewBusy] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const loadConversations = useCallback(async () => {
    try {
      const list = await api.listConversations();
      setConversations(list);
    } catch {
      // Non-fatal on initial load
    }
  }, []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleSelectConversation = async (id: string) => {
    setError(null);
    try {
      const detail = await api.getConversation(id);
      setConversationId(detail.id);
      setMessages(
        detail.messages.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          tool_calls: m.tool_calls || [],
        })),
      );
      setMobileTab("chat");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load conversation.");
    }
  };

  const handleNewChat = () => {
    abortRef.current?.abort();
    setConversationId(null);
    setMessages([]);
    setError(null);
    setMobileTab("chat");
  };

  const sendMessageText = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || sending) return;

      setError(null);
      setInput("");
      setSending(true);
      setMobileTab("chat");

      const userMsgId = `u-${Date.now()}`;
      const assistantMsgId = `a-${Date.now()}`;

      setMessages((prev) => [
        ...prev,
        { id: userMsgId, role: "user", content: trimmed, tool_calls: [] },
        { id: assistantMsgId, role: "assistant", content: "", tool_calls: [] },
      ]);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const finalRes = await streamChat(
          trimmed,
          conversationId,
          {
            onConversation: (cid) => {
              setConversationId(cid);
            },
            onToolStart: (toolName, actionLabel, args) => {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantMsgId
                    ? {
                        ...m,
                        tool_calls: [
                          ...m.tool_calls,
                          {
                            tool_name: toolName,
                            status: "running",
                            action_label: actionLabel,
                            result_label: actionLabel,
                            arguments: args,
                            result: null,
                            error: null,
                            duration_ms: 0,
                          },
                        ],
                      }
                    : m,
                ),
              );
            },
            onToolResult: (trace) => {
              setMessages((prev) =>
                prev.map((m) => {
                  if (m.id !== assistantMsgId) return m;
                  const idx = m.tool_calls.findIndex(
                    (t) => t.tool_name === trace.tool_name && t.status === "running",
                  );
                  if (idx === -1) {
                    return { ...m, tool_calls: [...m.tool_calls, trace] };
                  }
                  const updated = [...m.tool_calls];
                  updated[idx] = trace;
                  return { ...m, tool_calls: updated };
                }),
              );
            },
            onFinal: (finalPayload) => {
              setConversationId(finalPayload.conversation_id);
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantMsgId
                    ? {
                        ...m,
                        content: finalPayload.message,
                        tool_calls: finalPayload.tool_calls,
                        preview: finalPayload.preview,
                        order: finalPayload.order,
                      }
                    : m,
                ),
              );
              if (finalPayload.cart) {
                setCartDirect(finalPayload.cart);
              } else {
                refreshCart().catch(() => {});
              }
            },
          },
          controller.signal,
        );

        setConversationId(finalRes.conversation_id);
        loadConversations();
      } catch (err) {
        const errMsg = err instanceof ApiError ? err.message : "Failed to reach Genie.";
        setError(errMsg);
        // Preserve conversation history; annotate empty assistant placeholder cleanly
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId && !m.content
              ? { ...m, content: `Unable to complete request: ${errMsg}` }
              : m,
          ),
        );
      } finally {
        setSending(false);
        abortRef.current = null;
      }
    },
    [conversationId, sending, setCartDirect, refreshCart, loadConversations],
  );

  useEffect(() => {
    if (initialPrompt) {
      onConsumeInitialPrompt?.();
      sendMessageText(initialPrompt);
    }
  }, [initialPrompt, onConsumeInitialPrompt, sendMessageText]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendMessageText(input);
  };

  const handlePreviewFromCart = async () => {
    setPreviewBusy(true);
    setError(null);
    try {
      const preview = await api.previewOrder(false);
      onOpenPreviewModal(preview);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not generate order preview.");
    } finally {
      setPreviewBusy(false);
    }
  };

  return (
    <div className="mx-auto flex h-[calc(100vh-4.25rem)] max-w-7xl flex-col px-3 py-3 sm:px-6 sm:py-4">
      {/* Mobile / Tablet switcher so chat, cart, and history never overlap */}
      <div className="mb-3 grid grid-cols-3 gap-1.5 rounded-xl border border-[#EFE3D5] bg-white p-1 lg:hidden">
        <button
          type="button"
          onClick={() => setMobileTab("chat")}
          className={`rounded-lg py-1.5 text-xs font-semibold ${
            mobileTab === "chat" ? "bg-[#EA580C] text-white" : "text-[#574C43]"
          }`}
        >
          Genie Chat
        </button>
        <button
          type="button"
          onClick={() => setMobileTab("cart")}
          className={`rounded-lg py-1.5 text-xs font-semibold ${
            mobileTab === "cart" ? "bg-[#EA580C] text-white" : "text-[#574C43]"
          }`}
        >
          Cart ({cart.total_items})
        </button>
        <button
          type="button"
          onClick={() => setMobileTab("history")}
          className={`rounded-lg py-1.5 text-xs font-semibold ${
            mobileTab === "history" ? "bg-[#EA580C] text-white" : "text-[#574C43]"
          }`}
        >
          History ({conversations.length})
        </button>
      </div>

      <div className="flex min-h-0 flex-1 gap-4">
        {/* Left Sidebar: New Chat + History + Quick Links */}
        <aside
          className={`${
            mobileTab === "history" ? "flex w-full" : "hidden"
          } min-h-0 flex-col rounded-2xl border border-[#EFE3D5] bg-white p-3 shadow-xs lg:flex lg:w-64 lg:shrink-0`}
        >
          <button
            type="button"
            onClick={handleNewChat}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#EA580C] px-3.5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#C2410C]"
          >
            <MessageSquarePlus className="h-4 w-4" />
            New Chat
          </button>

          <div className="mt-4 flex items-center gap-1.5 px-2 text-xs font-semibold uppercase tracking-wide text-[#8C7A6B]">
            <History className="h-3.5 w-3.5" />
            Conversations
          </div>

          <div className="mt-2 flex-1 space-y-1 overflow-y-auto pr-1">
            {conversations.length === 0 ? (
              <p className="px-2 py-3 text-xs text-[#8C7A6B]">No past conversations yet.</p>
            ) : (
              conversations.map((conv) => (
                <button
                  key={conv.id}
                  type="button"
                  onClick={() => handleSelectConversation(conv.id)}
                  className={`w-full truncate rounded-xl px-3 py-2 text-left text-xs font-medium transition ${
                    conversationId === conv.id
                      ? "bg-[#FFF0E5] text-[#C2410C]"
                      : "text-[#574C43] hover:bg-[#FDF5EC]"
                  }`}
                  title={conv.title}
                >
                  {conv.title}
                </button>
              ))
            )}
          </div>

          <div className="mt-3 space-y-1 border-t border-[#F2E8DC] pt-3">
            <button
              type="button"
              onClick={() => onNavigate("home")}
              className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-[#574C43] hover:bg-[#FDF5EC]"
            >
              <Compass className="h-4 w-4 text-[#EA580C]" />
              Home
            </button>
            <button
              type="button"
              onClick={() => onNavigate("orders")}
              className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-[#574C43] hover:bg-[#FDF5EC]"
            >
              <ClipboardList className="h-4 w-4 text-[#EA580C]" />
              My Orders
            </button>
            <button
              type="button"
              onClick={() => onNavigate("profile")}
              className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-[#574C43] hover:bg-[#FDF5EC]"
            >
              <UserIcon className="h-4 w-4 text-[#EA580C]" />
              My Profile
            </button>
          </div>
        </aside>

        {/* Center: Main Chat Panel */}
        <section
          className={`${
            mobileTab === "chat" ? "flex" : "hidden"
          } min-h-0 flex-1 flex-col rounded-2xl border border-[#EFE3D5] bg-white shadow-xs lg:flex`}
        >
          <div className="flex items-center justify-between border-b border-[#F2E8DC] px-4 py-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#FFF0E5] text-[#EA580C]">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <h1 className="text-sm font-bold text-[#1E1B18]">Genie AI Ordering Assistant</h1>
                <p className="text-[11px] text-[#7A6B5D]">
                  Backed by real-time MCP commerce tools &amp; safety guardrails
                </p>
              </div>
            </div>
          </div>

          {error && (
            <div className="mx-4 mt-3 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {/* Message Feed */}
          <div className="flex-1 space-y-4 overflow-y-auto p-4 sm:p-5">
            {messages.length === 0 ? (
              <div className="mx-auto max-w-xl py-8 text-center">
                <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FFF0E5] text-[#EA580C]">
                  <Sparkles className="h-6 w-6" />
                </div>
                <p className="rounded-2xl border border-[#EFE3D5] bg-[#FFFDF9] p-4 text-sm leading-relaxed text-[#1E1B18]">
                  {GENIE_WELCOME_MESSAGE}
                </p>
                <div className="mt-5 grid gap-2 sm:grid-cols-2">
                  {GENIE_SUGGESTED_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      disabled={sending}
                      onClick={() => sendMessageText(prompt)}
                      className="rounded-xl border border-[#E8D8C8] bg-[#FFFDFB] px-3.5 py-2.5 text-left text-xs font-medium text-[#574C43] transition hover:border-[#EA580C] hover:bg-[#FFF5EC] hover:text-[#9A3412]"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm sm:max-w-[80%] ${
                      msg.role === "user"
                        ? "bg-[#EA580C] text-white"
                        : "border border-[#EFE3D5] bg-[#FFFDF9] text-[#1E1B18]"
                    }`}
                  >
                    {msg.role === "assistant" && msg.tool_calls.length > 0 && (
                      <ToolTraceList traces={msg.tool_calls} />
                    )}

                    {msg.content ? (
                      <div className="whitespace-pre-wrap leading-relaxed">
                        {renderInlineFormattedText(msg.content)}
                      </div>
                    ) : (
                      <div className="text-xs italic text-[#7A6B5D]">
                        Genie is working on your request...
                      </div>
                    )}

                    {msg.preview && (
                      <div className="mt-3 rounded-xl border border-orange-200 bg-[#FFF5EC] p-3 text-xs text-[#1E1B18]">
                        <div className="flex items-center justify-between gap-2">
                          <span className="inline-flex items-center gap-1.5 font-bold text-[#9A3412]">
                            <ShieldCheck className="h-4 w-4 text-[#EA580C]" />
                            Order Preview Ready (₹{msg.preview.total_amount})
                          </span>
                          <button
                            type="button"
                            onClick={() => onOpenPreviewModal(msg.preview!)}
                            className="rounded-lg bg-[#EA580C] px-3 py-1.5 font-semibold text-white hover:bg-[#C2410C]"
                          >
                            Review &amp; Confirm
                          </button>
                        </div>
                      </div>
                    )}

                    {msg.order && (
                      <div className="mt-3 flex items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                        <span className="inline-flex items-center gap-1.5 font-semibold">
                          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                          Order {msg.order.id} placed ({msg.order.status})
                        </span>
                        <button
                          type="button"
                          onClick={() => onNavigate("orders")}
                          className="font-semibold text-emerald-800 underline"
                        >
                          Track Order
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
            <div ref={bottomRef} />
          </div>

          {/* Input Composer */}
          <form
            onSubmit={handleSubmit}
            className="flex items-center gap-2 border-t border-[#F2E8DC] bg-[#FFFDF9] p-3 sm:p-4"
          >
            <input
              type="text"
              value={input}
              disabled={sending}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask Genie for dishes, budget meals, swaps, or order confirmation..."
              className="flex-1 rounded-xl border border-[#E6D6C5] bg-white px-4 py-2.5 text-sm outline-none focus:border-[#EA580C] disabled:opacity-60"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#EA580C] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#C2410C] disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              <span className="hidden sm:inline">{sending ? "Streaming..." : "Send"}</span>
            </button>
          </form>
        </section>

        {/* Right: Live Cart Panel */}
        <aside
          className={`${
            mobileTab === "cart" ? "flex w-full" : "hidden"
          } min-h-0 flex-col lg:flex lg:w-88 lg:shrink-0 xl:w-96`}
        >
          <CartPanel onPreviewOrder={handlePreviewFromCart} previewBusy={previewBusy} />
        </aside>
      </div>
    </div>
  );
}
