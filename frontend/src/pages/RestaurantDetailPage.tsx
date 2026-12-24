import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Clock,
  Flame,
  MapPin,
  Plus,
  ShieldAlert,
  Star,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useCart } from "../context/CartContext";
import { api, ApiError } from "../services/api";
import type { Dish, MenuResponse } from "../types/api";

interface RestaurantDetailPageProps {
  restaurantId: string;
  onBack: () => void;
}

export function RestaurantDetailPage({ restaurantId, onBack }: RestaurantDetailPageProps) {
  const { user } = useAuth();
  const { cart, addToCart } = useCart();
  const [menuData, setMenuData] = useState<MenuResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [addingDishId, setAddingDishId] = useState<string | null>(null);
  const [dishSearch, setDishSearch] = useState("");
  const [onlySafe, setOnlySafe] = useState(true);
  const [conflictDish, setConflictDish] = useState<Dish | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await api.getMenu(restaurantId, {
          respect_user_guardrails: onlySafe,
          query: dishSearch.trim() || undefined,
        });
        if (active) setMenuData(res);
      } catch (err) {
        if (active) {
          setError(err instanceof ApiError ? err.message : "Failed to load menu.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [restaurantId, onlySafe, dishSearch]);

  const checkDishRestriction = (dish: Dish): string | null => {
    if (!menuData?.restaurant.is_open) return "Restaurant closed";
    if (!user) return null;
    if (user.diet === "jain" && (!dish.jain_friendly || dish.veg_type !== "veg")) {
      return "Not Jain-friendly";
    }
    if (user.diet === "veg" && dish.veg_type !== "veg") {
      return "Not vegetarian";
    }
    if (user.diet === "eggetarian" && dish.veg_type === "nonveg") {
      return "Non-veg item";
    }
    const conflicts = dish.allergens.filter((a) => user.allergens.includes(a));
    if (conflicts.length > 0) {
      return `Contains ${conflicts.join(", ")}`;
    }
    return null;
  };

  const handleAdd = async (dish: Dish, replaceExisting = false) => {
    setActionError(null);
    setAddingDishId(dish.id);
    try {
      await addToCart(dish.id, 1, replaceExisting);
      setConflictDish(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setConflictDish(dish);
      } else {
        setActionError(err instanceof ApiError ? err.message : "Could not add dish to cart.");
      }
    } finally {
      setAddingDishId(null);
    }
  };

  if (loading && !menuData) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <div className="h-44 animate-pulse rounded-3xl border border-[#EFE3D5] bg-white" />
      </div>
    );
  }

  if (error || !menuData) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <button
          type="button"
          onClick={onBack}
          className="mb-4 inline-flex items-center gap-1.5 text-sm font-semibold text-[#C2410C]"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to restaurants
        </button>
        <div className="rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-700">
          {error || "Restaurant not found."}
        </div>
      </div>
    );
  }

  const { restaurant, dishes } = menuData;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <button
        type="button"
        onClick={onBack}
        className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#574C43] hover:text-[#C2410C]"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Explore
      </button>

      {/* Restaurant Header */}
      <div className="rounded-3xl border border-[#EFE3D5] bg-white p-6 shadow-xs">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-lg bg-[#FFF0E5] px-2.5 py-1 text-xs font-semibold text-[#C2410C]">
                {restaurant.cuisine}
              </span>
              <span
                className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                  restaurant.is_open
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-red-50 text-red-700"
                }`}
              >
                {restaurant.is_open ? "Open Now" : "Closed"}
              </span>
            </div>
            <h1 className="mt-2.5 text-2xl font-bold text-[#1E1B18] sm:text-3xl">
              {restaurant.name}
            </h1>
            <p className="mt-1.5 flex flex-wrap items-center gap-4 text-sm text-[#6B5E53]">
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-4 w-4 text-[#EA580C]" />
                {restaurant.city} ({restaurant.lat.toFixed(3)}, {restaurant.lng.toFixed(3)})
              </span>
              <span className="inline-flex items-center gap-1">
                <Clock className="h-4 w-4 text-[#EA580C]" />
                Hours: {restaurant.open_hours} · Est. {restaurant.estimated_eta_minutes ?? "—"} min
              </span>
            </p>
            {/* Catalogue description is always rendered as plain inert text */}
            <p className="mt-3 rounded-xl bg-[#FDF8F3] px-3 py-2 text-xs text-[#6B5E53]">
              {restaurant.description}
            </p>
          </div>

          <div className="flex shrink-0 items-center gap-2 rounded-2xl border border-[#EFE3D5] bg-[#FFFDFB] px-4 py-3">
            <Star className="h-5 w-5 fill-emerald-600 text-emerald-600" />
            <div>
              <div className="text-lg font-bold text-[#1E1B18]">{restaurant.rating.toFixed(1)}</div>
              <div className="text-[11px] text-[#7A6B5D]">Rating</div>
            </div>
          </div>
        </div>

        {!restaurant.is_open && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            This restaurant is currently closed and cannot accept orders.
          </div>
        )}
      </div>

      {/* Menu Filter Bar */}
      <div className="flex flex-col justify-between gap-3 rounded-2xl border border-[#EFE3D5] bg-white p-4 sm:flex-row sm:items-center">
        <input
          type="text"
          value={dishSearch}
          onChange={(e) => setDishSearch(e.target.value)}
          placeholder="Filter menu dishes..."
          className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2 text-sm outline-none focus:border-[#EA580C] sm:max-w-xs"
        />

        <label className="flex cursor-pointer items-center gap-2 text-sm font-medium text-[#574C43]">
          <input
            type="checkbox"
            checked={onlySafe}
            onChange={(e) => setOnlySafe(e.target.checked)}
            className="h-4 w-4 rounded accent-[#EA580C]"
          />
          Show only dishes matching my diet &amp; allergen profile
        </label>
      </div>

      {actionError && (
        <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-700">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {conflictDish && (
        <div className="flex flex-col justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 sm:flex-row sm:items-center">
          <div className="text-sm text-amber-900">
            Your cart currently has items from <strong>{cart.restaurant_name || cart.restaurant_id}</strong>.
            Replace your existing cart with <strong>{conflictDish.name}</strong>?
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setConflictDish(null)}
              className="rounded-xl border border-amber-300 bg-white px-3 py-1.5 text-xs font-semibold text-amber-900"
            >
              Keep Existing
            </button>
            <button
              type="button"
              onClick={() => handleAdd(conflictDish, true)}
              className="rounded-xl bg-[#EA580C] px-3 py-1.5 text-xs font-semibold text-white"
            >
              Replace Cart
            </button>
          </div>
        </div>
      )}

      {/* Dish List */}
      <div className="grid gap-4 sm:grid-cols-2">
        {dishes.map((dish) => {
          const restriction = checkDishRestriction(dish);
          const inCartQty =
            cart.items.find((i) => i.dish_id === dish.id)?.quantity || 0;
          return (
            <div
              key={dish.id}
              className={`flex flex-col justify-between rounded-2xl border bg-white p-4 shadow-xs ${
                restriction ? "border-[#EAE2D8] bg-[#FAF6F1]" : "border-[#EFE3D5]"
              }`}
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <span
                      className={`inline-block h-3 w-3 shrink-0 rounded-full ${
                        dish.veg_type === "veg"
                          ? "bg-emerald-600"
                          : dish.veg_type === "egg"
                            ? "bg-amber-500"
                            : "bg-red-600"
                      }`}
                    />
                    <h3 className="text-base font-bold text-[#1E1B18]">{dish.name}</h3>
                  </div>
                  <span className="text-base font-bold text-[#1E1B18]">₹{dish.price}</span>
                </div>

                <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs">
                  <span className="rounded bg-[#F7EFE6] px-2 py-0.5 font-medium uppercase text-[#574C43]">
                    {dish.veg_type}
                  </span>
                  {dish.jain_friendly && (
                    <span className="rounded bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700">
                      Jain Friendly
                    </span>
                  )}
                  <span className="inline-flex items-center gap-1 rounded bg-orange-50 px-2 py-0.5 font-medium text-[#C2410C]">
                    <Flame className="h-3 w-3" />
                    Spice {dish.spice_level}/5
                  </span>
                  <span className="inline-flex items-center gap-1 text-[#6B5E53]">
                    <Clock className="h-3 w-3" />
                    Prep {dish.prep_minutes}m
                  </span>
                  <span className="inline-flex items-center gap-0.5 text-[#6B5E53]">
                    <Star className="h-3 w-3 fill-amber-500 text-amber-500" />
                    {dish.rating.toFixed(1)}
                  </span>
                </div>

                {dish.allergens.length > 0 && (
                  <div className="mt-2 text-xs text-[#7A6B5D]">
                    Allergens:{" "}
                    <span className="font-medium text-[#574C43]">
                      {dish.allergens.join(", ")}
                    </span>
                  </div>
                )}
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-[#F4EAE0] pt-3">
                {restriction ? (
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-red-700">
                    <ShieldAlert className="h-4 w-4" />
                    Blocked: {restriction}
                  </span>
                ) : (
                  <span className="text-xs text-[#7A6B5D]">
                    {dish.estimated_eta_minutes ? `ETA ~${dish.estimated_eta_minutes} min` : ""}
                  </span>
                )}

                <button
                  type="button"
                  disabled={Boolean(restriction) || addingDishId === dish.id}
                  onClick={() => handleAdd(dish)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#EA580C] px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-[#C2410C] disabled:cursor-not-allowed disabled:bg-stone-300"
                >
                  <Plus className="h-3.5 w-3.5" />
                  {addingDishId === dish.id
                    ? "Adding..."
                    : inCartQty > 0
                      ? `Add More (${inCartQty})`
                      : "Add to Cart"}
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
