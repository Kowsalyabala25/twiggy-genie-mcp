export type DietType = "veg" | "jain" | "eggetarian" | "nonveg";

export interface UserProfile {
  id: string;
  email: string;
  name: string;
  address: string;
  city: string;
  lat: number;
  lng: number;
  diet: DietType;
  allergens: string[];
  default_budget: number | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export interface RegisterPayload {
  email: string;
  password: string;
  name: string;
  address: string;
  city: string;
  diet: DietType;
  allergens: string[];
  default_budget: number | null;
}

export interface ProfileUpdatePayload {
  name?: string;
  address?: string;
  city?: string;
  diet?: DietType;
  allergens?: string[];
  default_budget?: number | null;
}

export interface RestaurantSummary {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  distance_km: number | null;
  estimated_eta_minutes: number | null;
}

export interface RestaurantDetail extends RestaurantSummary {
  dish_count: number;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
  estimated_eta_minutes: number | null;
}

export interface MenuResponse {
  restaurant: RestaurantSummary;
  total_dishes: number;
  dishes: Dish[];
}

export interface CartItem {
  dish_id: string;
  dish_name: string;
  veg_type: string;
  jain_friendly: boolean;
  allergens: string[];
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface CartResponse {
  restaurant_id: string | null;
  restaurant_name: string | null;
  restaurant_is_open: boolean | null;
  items: CartItem[];
  total_items: number;
  total_amount: number;
  estimated_eta_minutes: number | null;
  requires_high_value_confirm: boolean;
}

export interface OrderPreviewResponse {
  confirmation_id: string;
  restaurant_id: string;
  restaurant_name: string;
  items: CartItem[];
  total_amount: number;
  prep_minutes: number;
  travel_minutes: number;
  eta_minutes: number;
  delivery_address: string;
  requires_high_value_confirm: boolean;
  high_value_confirmed: boolean;
  budget_warning: string | null;
  expires_at: string;
}

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export type OrderStatus =
  | "PLACED"
  | "ACCEPTED"
  | "PREPARING"
  | "OUT_FOR_DELIVERY"
  | "DELIVERED"
  | "CANCELLED";

export interface OrderResponse {
  id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: OrderStatus;
  total_amount: number;
  prep_minutes: number;
  travel_minutes: number;
  eta_minutes: number;
  delivery_address: string;
  placed_at: string;
  accepted_at: string | null;
  preparing_at: string | null;
  out_for_delivery_at: string | null;
  delivered_at: string | null;
  cancelled_at: string | null;
  items: OrderItem[];
}

export interface CancelOrderResponse {
  id: string;
  status: OrderStatus;
  cancelled_at: string;
  message: string;
}

export interface ToolTraceItem {
  tool_name: string;
  status: "completed" | "failed" | "running";
  action_label: string;
  result_label: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown> | null;
  error: string | null;
  duration_ms: number;
}

export interface AgentUsageMetrics {
  model: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
  latency_ms: number;
}

export interface ChatResponse {
  conversation_id: string;
  message: string;
  tool_calls: ToolTraceItem[];
  cart: CartResponse | null;
  preview: OrderPreviewResponse | null;
  order: OrderResponse | null;
  usage: AgentUsageMetrics | null;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ConversationMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_calls: ToolTraceItem[];
  created_at: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ConversationMessage[];
}
