import type {
  CancelOrderResponse,
  CartResponse,
  ChatResponse,
  ConversationDetail,
  ConversationSummary,
  MenuResponse,
  OrderPreviewResponse,
  OrderResponse,
  ProfileUpdatePayload,
  RegisterPayload,
  RestaurantDetail,
  RestaurantSummary,
  TokenResponse,
  ToolTraceItem,
  UserProfile,
} from "../types/api";

const TOKEN_STORAGE_KEY = "twiggy_genie_token";

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  requireAuth = true,
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }

  const token = getStoredToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  } else if (requireAuth) {
    throw new ApiError(401, "You must be signed in to perform this action.");
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new ApiError(0, "Unable to reach the Twiggy Genie server. Check your connection.");
  }

  if (response.status === 401 && requireAuth) {
    unauthorizedHandler?.();
  }

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const data = (await response.json()) as { detail?: string };
      if (data?.detail) {
        detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // Ignore non-JSON error body
    }
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export const api = {
  // Auth & Profile
  register(payload: RegisterPayload): Promise<TokenResponse> {
    return request<TokenResponse>(
      "/api/auth/register",
      { method: "POST", body: JSON.stringify(payload) },
      false,
    );
  },

  login(email: string, password: string): Promise<TokenResponse> {
    return request<TokenResponse>(
      "/api/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) },
      false,
    );
  },

  getMe(): Promise<UserProfile> {
    return request<UserProfile>("/api/auth/me");
  },

  updateMe(payload: ProfileUpdatePayload): Promise<UserProfile> {
    return request<UserProfile>("/api/auth/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  // Restaurants & Menus
  searchRestaurants(params: {
    city?: string;
    cuisine?: string;
    query?: string;
    veg_only?: boolean;
    jain_only?: boolean;
    max_price?: number;
    min_rating?: number;
    max_spice?: number;
    max_eta_minutes?: number;
    open_only?: boolean;
    limit?: number;
  }): Promise<RestaurantSummary[]> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<RestaurantSummary[]>(`/api/restaurants${suffix}`, {}, false);
  },

  getRestaurant(restaurantId: string): Promise<RestaurantDetail> {
    return request<RestaurantDetail>(`/api/restaurants/${encodeURIComponent(restaurantId)}`, {}, false);
  },

  getMenu(
    restaurantId: string,
    params: {
      veg_type?: string;
      jain_only?: boolean;
      max_price?: number;
      max_spice?: number;
      query?: string;
      respect_user_guardrails?: boolean;
    } = {},
  ): Promise<MenuResponse> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<MenuResponse>(
      `/api/restaurants/${encodeURIComponent(restaurantId)}/menu${suffix}`,
      {},
      false,
    );
  },

  // Cart
  getCart(): Promise<CartResponse> {
    return request<CartResponse>("/api/cart");
  },

  addToCart(
    dishId: string,
    quantity = 1,
    replaceExistingRestaurant = false,
  ): Promise<CartResponse> {
    return request<CartResponse>("/api/cart/items", {
      method: "POST",
      body: JSON.stringify({
        dish_id: dishId,
        quantity,
        replace_existing_restaurant: replaceExistingRestaurant,
      }),
    });
  },

  updateCartItem(dishId: string, quantity: number): Promise<CartResponse> {
    return request<CartResponse>(`/api/cart/items/${encodeURIComponent(dishId)}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    });
  },

  removeCartItem(dishId: string): Promise<CartResponse> {
    return request<CartResponse>(`/api/cart/items/${encodeURIComponent(dishId)}`, {
      method: "DELETE",
    });
  },

  clearCart(): Promise<CartResponse> {
    return request<CartResponse>("/api/cart", { method: "DELETE" });
  },

  // Orders & Confirmation
  previewOrder(highValueConfirmed = false): Promise<OrderPreviewResponse> {
    return request<OrderPreviewResponse>("/api/orders/preview", {
      method: "POST",
      body: JSON.stringify({ high_value_confirmed: highValueConfirmed }),
    });
  },

  placeOrder(confirmationId: string, highValueConfirmed = false): Promise<OrderResponse> {
    return request<OrderResponse>("/api/orders", {
      method: "POST",
      body: JSON.stringify({
        confirmation_id: confirmationId,
        high_value_confirmed: highValueConfirmed,
      }),
    });
  },

  listOrders(): Promise<OrderResponse[]> {
    return request<OrderResponse[]>("/api/orders");
  },

  trackOrder(orderId: string): Promise<OrderResponse> {
    return request<OrderResponse>(`/api/orders/${encodeURIComponent(orderId)}`);
  },

  cancelOrder(orderId: string): Promise<CancelOrderResponse> {
    return request<CancelOrderResponse>(`/api/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: "POST",
    });
  },

  // Conversations
  listConversations(): Promise<ConversationSummary[]> {
    return request<ConversationSummary[]>("/api/chat/conversations");
  },

  getConversation(conversationId: string): Promise<ConversationDetail> {
    return request<ConversationDetail>(`/api/chat/conversations/${encodeURIComponent(conversationId)}`);
  },
};

export interface StreamChatCallbacks {
  onConversation?: (conversationId: string) => void;
  onToolStart?: (toolName: string, actionLabel: string, args: Record<string, unknown>) => void;
  onToolResult?: (trace: ToolTraceItem) => void;
  onFinal?: (response: ChatResponse) => void;
}

/**
 * Streams POST /api/chat over Server-Sent Events using fetch + ReadableStream.
 */
export async function streamChat(
  message: string,
  conversationId: string | null,
  callbacks: StreamChatCallbacks,
  signal?: AbortSignal,
): Promise<ChatResponse> {
  const token = getStoredToken();
  if (!token) {
    throw new ApiError(401, "Session expired. Please log in again.");
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        message,
        conversation_id: conversationId,
        stream: true,
      }),
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(499, "Stream cancelled.");
    }
    throw new ApiError(0, "Network error while connecting to Genie.");
  }

  if (response.status === 401) {
    unauthorizedHandler?.();
    throw new ApiError(401, "Your session expired. Please sign in again.");
  }

  if (!response.ok) {
    let detail = `Chat request failed (${response.status})`;
    try {
      const json = (await response.json()) as { detail?: string };
      if (json?.detail) detail = json.detail;
    } catch {
      // ignore
    }
    throw new ApiError(response.status, detail);
  }

  if (!response.body) {
    throw new ApiError(500, "Streaming response body unavailable.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let finalResponse: ChatResponse | null = null;

  const processBlock = (rawBlock: string) => {
    const lines = rawBlock.split(/\r?\n/);
    let eventType = "message";
    const dataLines: string[] = [];

    for (const line of lines) {
      if (line.startsWith("event:")) {
        eventType = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }

    if (dataLines.length === 0) return;
    const rawJson = dataLines.join("\n");
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(rawJson) as Record<string, unknown>;
    } catch {
      return;
    }

    if (eventType === "conversation" && typeof parsed.conversation_id === "string") {
      callbacks.onConversation?.(parsed.conversation_id);
    } else if (eventType === "tool_start") {
      callbacks.onToolStart?.(
        String(parsed.tool_name || ""),
        String(parsed.action_label || "Running tool..."),
        (parsed.arguments as Record<string, unknown>) || {},
      );
    } else if (eventType === "tool_result") {
      callbacks.onToolResult?.(parsed as unknown as ToolTraceItem);
    } else if (eventType === "final") {
      finalResponse = parsed as unknown as ChatResponse;
      callbacks.onFinal?.(finalResponse);
    } else if (eventType === "error") {
      throw new ApiError(
        Number(parsed.status_code || 500),
        String(parsed.detail || "Genie failed to process your request."),
      );
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let sepIndex = buffer.search(/\r?\n\r?\n/);
    while (sepIndex !== -1) {
      const block = buffer.slice(0, sepIndex);
      const match = buffer.slice(sepIndex).match(/^\r?\n\r?\n/);
      buffer = buffer.slice(sepIndex + (match ? match[0].length : 2));
      if (block.trim()) {
        processBlock(block);
      }
      sepIndex = buffer.search(/\r?\n\r?\n/);
    }
  }

  if (buffer.trim()) {
    processBlock(buffer);
  }

  if (!finalResponse) {
    throw new ApiError(500, "Connection closed before Genie finished responding.");
  }

  return finalResponse;
}
