import { useState } from "react";
import { AlertTriangle, Clock, Minus, Plus, ShoppingBag, Trash2 } from "lucide-react";
import { useCart } from "../context/CartContext";
import { ApiError } from "../services/api";

interface CartPanelProps {
  onPreviewOrder: () => Promise<void>;
  previewBusy?: boolean;
}

export function CartPanel({ onPreviewOrder, previewBusy = false }: CartPanelProps) {
  const { cart, cartLoading, updateItemQuantity, removeItem, clearCart } = useCart();
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyDishId, setBusyDishId] = useState<string | null>(null);

  const handleQty = async (dishId: string, nextQty: number) => {
    setActionError(null);
    setBusyDishId(dishId);
    try {
      await updateItemQuantity(dishId, nextQty);
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Could not update item quantity.");
    } finally {
      setBusyDishId(null);
    }
  };

  const handleRemove = async (dishId: string) => {
    setActionError(null);
    setBusyDishId(dishId);
    try {
      await removeItem(dishId);
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Could not remove item.");
    } finally {
      setBusyDishId(null);
    }
  };

  const handleClear = async () => {
    setActionError(null);
    try {
      await clearCart();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Could not clear cart.");
    }
  };

  return (
    <div className="flex h-full flex-col rounded-2xl border border-[#EFE3D5] bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-[#F2E8DC] px-4 py-3.5">
        <div className="flex items-center gap-2">
          <ShoppingBag className="h-5 w-5 text-[#EA580C]" />
          <h2 className="text-base font-bold text-[#1E1B18]">Live Cart</h2>
          {cart.total_items > 0 && (
            <span className="rounded-full bg-[#FFF0E5] px-2 py-0.5 text-xs font-semibold text-[#C2410C]">
              {cart.total_items}
            </span>
          )}
        </div>
        {cart.items.length > 0 && (
          <button
            type="button"
            onClick={handleClear}
            className="text-xs font-medium text-[#8C7A6B] hover:text-red-600"
          >
            Clear all
          </button>
        )}
      </div>

      {actionError && (
        <div className="mx-4 mt-3 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {cartLoading && cart.items.length === 0 ? (
        <div className="flex flex-1 items-center justify-center p-6 text-sm text-[#7A6B5D]">
          Loading cart...
        </div>
      ) : cart.items.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center p-6 text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-[#FDF3E7] text-[#EA580C]">
            <ShoppingBag className="h-6 w-6" />
          </div>
          <p className="text-sm font-semibold text-[#1E1B18]">Your cart is empty</p>
          <p className="mt-1 text-xs text-[#7A6B5D]">
            Add dishes from a restaurant menu or ask Genie to build your order.
          </p>
        </div>
      ) : (
        <>
          <div className="border-b border-[#F2E8DC] bg-[#FFF9F3] px-4 py-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="truncate text-sm font-semibold text-[#1E1B18]">
                {cart.restaurant_name || cart.restaurant_id}
              </span>
              {cart.estimated_eta_minutes && (
                <span className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-[#6B5E53]">
                  <Clock className="h-3.5 w-3.5 text-[#EA580C]" />
                  ~{cart.estimated_eta_minutes} min
                </span>
              )}
            </div>
            {cart.restaurant_is_open === false && (
              <p className="mt-1 text-xs font-medium text-red-600">
                This restaurant is currently closed.
              </p>
            )}
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto p-4">
            {cart.items.map((item) => {
              const busy = busyDishId === item.dish_id;
              return (
                <div
                  key={item.dish_id}
                  className="flex items-start justify-between gap-3 rounded-xl border border-[#F2E8DC] bg-[#FFFDFB] p-3"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`inline-block h-2.5 w-2.5 shrink-0 rounded-full ${
                          item.veg_type === "veg"
                            ? "bg-emerald-600"
                            : item.veg_type === "egg"
                              ? "bg-amber-500"
                              : "bg-red-600"
                        }`}
                      />
                      <span className="truncate text-sm font-semibold text-[#1E1B18]">
                        {item.dish_name}
                      </span>
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-[#7A6B5D]">
                      <span>₹{item.unit_price} each</span>
                      {item.jain_friendly && (
                        <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[11px] font-medium text-emerald-700">
                          Jain
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-col items-end gap-1.5">
                    <div className="flex items-center gap-1 rounded-lg border border-[#E6D6C5] bg-white px-1 py-0.5">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleQty(item.dish_id, item.quantity - 1)}
                        className="rounded p-1 text-[#574C43] hover:bg-[#FFF0E5] hover:text-[#C2410C] disabled:opacity-40"
                        aria-label="Decrease quantity"
                      >
                        <Minus className="h-3.5 w-3.5" />
                      </button>
                      <span className="min-w-5 text-center text-xs font-semibold text-[#1E1B18]">
                        {item.quantity}
                      </span>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleQty(item.dish_id, item.quantity + 1)}
                        className="rounded p-1 text-[#574C43] hover:bg-[#FFF0E5] hover:text-[#C2410C] disabled:opacity-40"
                        aria-label="Increase quantity"
                      >
                        <Plus className="h-3.5 w-3.5" />
                      </button>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-bold text-[#1E1B18]">₹{item.line_total}</span>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleRemove(item.dish_id)}
                        className="text-[#9E8E7E] hover:text-red-600 disabled:opacity-40"
                        aria-label="Remove item"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="border-t border-[#EFE3D5] bg-[#FFFDF9] p-4">
            <div className="space-y-1.5 text-sm">
              <div className="flex justify-between text-[#6B5E53]">
                <span>Subtotal</span>
                <span>₹{cart.total_amount}</span>
              </div>
              <div className="flex justify-between text-[#6B5E53]">
                <span>Delivery</span>
                <span className="text-emerald-700">Included</span>
              </div>
              <div className="flex justify-between border-t border-[#EFE3D5] pt-2 text-base font-bold text-[#1E1B18]">
                <span>Total</span>
                <span>₹{cart.total_amount}</span>
              </div>
            </div>

            {cart.requires_high_value_confirm && (
              <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>Orders above ₹2,000 require additional explicit confirmation.</span>
              </div>
            )}

            <button
              type="button"
              disabled={previewBusy || cart.restaurant_is_open === false}
              onClick={() => onPreviewOrder()}
              className="mt-3 w-full rounded-xl bg-[#EA580C] px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-[#C2410C] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {previewBusy ? "Preparing Preview..." : "Preview & Place Order"}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
