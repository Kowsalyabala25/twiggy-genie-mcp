import { useState } from "react";
import { AlertTriangle, CheckCircle2, Clock, MapPin, ShieldCheck, X } from "lucide-react";
import type { OrderPreviewResponse, OrderResponse } from "../types/api";
import { api, ApiError } from "../services/api";

interface OrderPreviewModalProps {
  preview: OrderPreviewResponse;
  onClose: () => void;
  onOrderPlaced: (order: OrderResponse) => void;
}

export function OrderPreviewModal({ preview, onClose, onOrderPlaced }: OrderPreviewModalProps) {
  const [highValueChecked, setHighValueChecked] = useState(preview.high_value_confirmed);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const needsHighValueAck = preview.requires_high_value_confirm && !highValueChecked;
  const expiresLabel = new Date(preview.expires_at).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });

  const handleConfirm = async () => {
    setError(null);
    setSubmitting(true);
    try {
      const order = await api.placeOrder(
        preview.confirmation_id,
        preview.requires_high_value_confirm ? highValueChecked : false,
      );
      onOrderPlaced(order);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to place order.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-xs">
      <div className="flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden rounded-2xl border border-[#EFE3D5] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#F2E8DC] px-5 py-4">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-[#EA580C]" />
            <div>
              <h2 className="text-lg font-bold text-[#1E1B18]">Confirm Your Order</h2>
              <p className="text-xs text-[#7A6B5D]">
                Confirmation ID: <code className="font-mono">{preview.confirmation_id.slice(0, 12)}...</code> · Expires at {expiresLabel}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-[#7A6B5D] hover:bg-[#F7EFE6] hover:text-[#1E1B18]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          <div className="rounded-xl border border-[#F2E8DC] bg-[#FFF9F3] p-3.5">
            <div className="text-sm font-bold text-[#1E1B18]">{preview.restaurant_name}</div>
            <div className="mt-1.5 flex flex-wrap gap-4 text-xs text-[#6B5E53]">
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5 text-[#EA580C]" />
                ETA {preview.eta_minutes} min ({preview.prep_minutes}m prep + {preview.travel_minutes}m travel)
              </span>
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-[#EA580C]" />
                {preview.delivery_address}
              </span>
            </div>
          </div>

          <div className="divide-y divide-[#F2E8DC] rounded-xl border border-[#EFE3D5]">
            {preview.items.map((item) => (
              <div key={item.dish_id} className="flex items-center justify-between px-4 py-2.5 text-sm">
                <div>
                  <span className="font-medium text-[#1E1B18]">{item.dish_name}</span>
                  <span className="ml-2 text-xs text-[#7A6B5D]">
                    {item.quantity} × ₹{item.unit_price}
                  </span>
                </div>
                <span className="font-semibold text-[#1E1B18]">₹{item.line_total}</span>
              </div>
            ))}
            <div className="flex items-center justify-between bg-[#FFFDF9] px-4 py-3 text-base font-bold text-[#1E1B18]">
              <span>Authoritative Total</span>
              <span>₹{preview.total_amount}</span>
            </div>
          </div>

          {preview.budget_warning && (
            <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <span>{preview.budget_warning}</span>
            </div>
          )}

          {preview.requires_high_value_confirm && (
            <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-orange-200 bg-orange-50 p-3.5 text-sm text-[#1E1B18]">
              <input
                type="checkbox"
                checked={highValueChecked}
                onChange={(e) => setHighValueChecked(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded accent-[#EA580C]"
              />
              <div>
                <div className="font-semibold text-[#9A3412]">
                  High-value order confirmation required (exceeds ₹2,000)
                </div>
                <div className="text-xs text-[#7C2D12]">
                  I explicitly confirm placing this ₹{preview.total_amount} order.
                </div>
              </div>
            </label>
          )}

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              {error}
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2.5 border-t border-[#F2E8DC] bg-[#FFFDF9] px-5 py-4">
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="rounded-xl border border-[#E6D6C5] bg-white px-4 py-2 text-sm font-semibold text-[#574C43] hover:bg-[#F7EFE6]"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={submitting || needsHighValueAck}
            onClick={handleConfirm}
            className="inline-flex items-center gap-2 rounded-xl bg-[#EA580C] px-5 py-2 text-sm font-semibold text-white shadow-xs hover:bg-[#C2410C] disabled:cursor-not-allowed disabled:opacity-50"
          >
            <CheckCircle2 className="h-4 w-4" />
            {submitting ? "Placing Order..." : "Confirm & Place Order"}
          </button>
        </div>
      </div>
    </div>
  );
}
