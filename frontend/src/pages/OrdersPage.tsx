import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Clock, MapPin, RefreshCw, XCircle } from "lucide-react";
import { api, ApiError } from "../services/api";
import type { OrderResponse, OrderStatus } from "../types/api";

const LIFECYCLE_STEPS: OrderStatus[] = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];

export function OrdersPage() {
  const [orders, setOrders] = useState<OrderResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancellingId, setCancellingId] = useState<string | null>(null);

  const fetchOrders = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    setError(null);
    try {
      const data = await api.listOrders();
      setOrders(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load orders.");
    } finally {
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOrders();
  }, [fetchOrders]);

  // Auto-poll active orders every 10 seconds so deterministic status updates appear live
  useEffect(() => {
    const hasActive = orders.some(
      (o) => o.status !== "DELIVERED" && o.status !== "CANCELLED",
    );
    if (!hasActive) return;
    const timer = setInterval(() => {
      fetchOrders(true);
    }, 10000);
    return () => clearInterval(timer);
  }, [orders, fetchOrders]);

  const handleCancel = async (orderId: string) => {
    setError(null);
    setCancellingId(orderId);
    try {
      await api.cancelOrder(orderId);
      await fetchOrders(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel order.");
    } finally {
      setCancellingId(null);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-[#1E1B18]">My Orders</h1>
          <p className="text-sm text-[#6B5E53]">
            Live order tracking across PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED.
          </p>
        </div>
        <button
          type="button"
          onClick={() => fetchOrders()}
          className="inline-flex items-center gap-1.5 rounded-xl border border-[#E6D6C5] bg-white px-3.5 py-2 text-xs font-semibold text-[#574C43] hover:border-[#EA580C] hover:text-[#C2410C]"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-4">
          {[1, 2].map((i) => (
            <div key={i} className="h-44 animate-pulse rounded-2xl border border-[#EFE3D5] bg-white" />
          ))}
        </div>
      ) : orders.length === 0 ? (
        <div className="rounded-2xl border border-[#EFE3D5] bg-white p-10 text-center">
          <p className="text-base font-semibold text-[#1E1B18]">No orders placed yet</p>
          <p className="mt-1 text-sm text-[#6B5E53]">
            Explore restaurants or ask Genie AI to build and confirm your first meal.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => {
            const activeIndex = LIFECYCLE_STEPS.indexOf(order.status);
            const canCancel = order.status === "PLACED" || order.status === "ACCEPTED";
            return (
              <div
                key={order.id}
                className="rounded-2xl border border-[#EFE3D5] bg-white p-5 shadow-xs"
              >
                <div className="flex flex-col justify-between gap-3 border-b border-[#F4EAE0] pb-4 sm:flex-row sm:items-center">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-[#C2410C]">{order.id}</span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          order.status === "CANCELLED"
                            ? "bg-red-50 text-red-700"
                            : order.status === "DELIVERED"
                              ? "bg-emerald-50 text-emerald-700"
                              : "bg-[#FFF0E5] text-[#C2410C]"
                        }`}
                      >
                        {order.status.replace(/_/g, " ")}
                      </span>
                    </div>
                    <h2 className="mt-1 text-lg font-bold text-[#1E1B18]">
                      {order.restaurant_name}
                    </h2>
                    <div className="mt-1 flex flex-wrap gap-4 text-xs text-[#6B5E53]">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5 text-[#EA580C]" />
                        {new Date(order.placed_at).toLocaleString()} · ETA {order.eta_minutes} min
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5 text-[#EA580C]" />
                        {order.delivery_address}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-3">
                    <div className="text-right">
                      <div className="text-xs text-[#7A6B5D]">Total</div>
                      <div className="text-lg font-bold text-[#1E1B18]">₹{order.total_amount}</div>
                    </div>
                    {canCancel && (
                      <button
                        type="button"
                        disabled={cancellingId === order.id}
                        onClick={() => handleCancel(order.id)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        {cancellingId === order.id ? "Cancelling..." : "Cancel Order"}
                      </button>
                    )}
                  </div>
                </div>

                {/* Progress Stepper */}
                {order.status !== "CANCELLED" && (
                  <div className="my-4 grid grid-cols-5 gap-2">
                    {LIFECYCLE_STEPS.map((step, idx) => {
                      const done = idx <= activeIndex;
                      return (
                        <div key={step} className="text-center">
                          <div
                            className={`mx-auto mb-1.5 flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-bold ${
                              done
                                ? "bg-[#EA580C] text-white"
                                : "bg-[#F3EAE1] text-[#8C7A6B]"
                            }`}
                          >
                            {done ? <CheckCircle2 className="h-3.5 w-3.5" /> : idx + 1}
                          </div>
                          <div
                            className={`text-[10px] font-semibold sm:text-[11px] ${
                              done ? "text-[#1E1B18]" : "text-[#8C7A6B]"
                            }`}
                          >
                            {step.replace(/_/g, " ")}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}

                {/* Items */}
                <div className="mt-3 rounded-xl bg-[#FDF8F3] px-4 py-3">
                  <div className="space-y-1 text-sm">
                    {order.items.map((item) => (
                      <div key={item.dish_id} className="flex justify-between text-[#574C43]">
                        <span>
                          {item.quantity} × {item.dish_name}
                        </span>
                        <span className="font-semibold text-[#1E1B18]">₹{item.line_total}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
