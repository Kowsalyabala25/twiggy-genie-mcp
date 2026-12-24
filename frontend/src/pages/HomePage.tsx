import { useEffect, useState } from "react";
import { Clock, MapPin, Search, Sparkles, Star, UtensilsCrossed } from "lucide-react";
import { CITIES, CUISINES } from "../constants/options";
import { useAuth } from "../context/AuthContext";
import { api, ApiError } from "../services/api";
import type { RestaurantSummary } from "../types/api";

interface HomePageProps {
  onSelectRestaurant: (restaurantId: string) => void;
  onOpenGenieChat: (initialPrompt?: string) => void;
}

export function HomePage({ onSelectRestaurant, onOpenGenieChat }: HomePageProps) {
  const { user } = useAuth();
  const [city, setCity] = useState<string>(user?.city || "Bengaluru");
  const [cuisine, setCuisine] = useState<string>("");
  const [query, setQuery] = useState<string>("");
  const [vegOnly, setVegOnly] = useState<boolean>(user?.diet === "veg");
  const [jainOnly, setJainOnly] = useState<boolean>(user?.diet === "jain");
  const [openOnly, setOpenOnly] = useState<boolean>(false);
  const [maxPrice, setMaxPrice] = useState<string>("");
  const [restaurants, setRestaurants] = useState<RestaurantSummary[]>([]);
  const [recommended, setRecommended] = useState<RestaurantSummary[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadRecommended() {
      if (!user) return;
      try {
        const recs = await api.searchRestaurants({
          city: user.city,
          veg_only: user.diet === "veg",
          jain_only: user.diet === "jain",
          max_price: user.default_budget || undefined,
          min_rating: 4.2,
          open_only: true,
          limit: 4,
        });
        if (active) setRecommended(recs);
      } catch {
        // Non-fatal
      }
    }
    loadRecommended();
    return () => {
      active = false;
    };
  }, [user]);

  useEffect(() => {
    let active = true;
    async function loadRestaurants() {
      setLoading(true);
      setError(null);
      try {
        const data = await api.searchRestaurants({
          city: city || undefined,
          cuisine: cuisine || undefined,
          query: query.trim() || undefined,
          veg_only: vegOnly,
          jain_only: jainOnly,
          max_price: maxPrice ? Number(maxPrice) : undefined,
          open_only: openOnly,
          limit: 60,
        });
        if (active) setRestaurants(data);
      } catch (err) {
        if (active) {
          setError(err instanceof ApiError ? err.message : "Failed to load restaurants.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    const timer = setTimeout(loadRestaurants, 200);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [city, cuisine, query, vegOnly, jainOnly, maxPrice, openOnly]);

  const priceBandText = (band: number) => "₹".repeat(Math.max(1, Math.min(4, band)));

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      {/* Discovery Hero + Search */}
      <section className="rounded-3xl border border-[#EFE3D5] bg-white p-5 shadow-xs sm:p-6">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#1E1B18] sm:text-3xl">
              Discover safe, delicious meals in {city || "your city"}
            </h1>
            <p className="mt-1 text-sm text-[#6B5E53]">
              Filtered automatically for your{" "}
              <span className="font-semibold uppercase text-[#1E1B18]">{user?.diet}</span>{" "}
              preference
              {user && user.allergens.length > 0
                ? ` and excluding ${user.allergens.join(", ")}`
                : ""}
              .
            </p>
          </div>
          <button
            type="button"
            onClick={() => onOpenGenieChat()}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-2xl bg-[#EA580C] px-5 py-3 text-sm font-semibold text-white shadow-xs transition hover:bg-[#C2410C]"
          >
            <Sparkles className="h-4 w-4" />
            Ask Genie to Order
          </button>
        </div>

        {/* Search + Filter Controls */}
        <div className="mt-5 grid gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8C7A6B]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search restaurants or dishes (e.g. Dosa, Biryani)..."
              className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] py-2.5 pl-10 pr-3.5 text-sm outline-none focus:border-[#EA580C]"
            />
          </div>

          <div className="md:col-span-3">
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2.5 text-sm outline-none focus:border-[#EA580C]"
            >
              <option value="">All Cities</option>
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <input
              type="number"
              min={50}
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
              placeholder="Max ₹"
              className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2.5 text-sm outline-none focus:border-[#EA580C]"
            />
          </div>

          <div className="flex items-center gap-2 md:col-span-2">
            <button
              type="button"
              onClick={() => setOpenOnly((v) => !v)}
              className={`w-full rounded-xl border px-3 py-2.5 text-xs font-semibold transition ${
                openOnly
                  ? "border-[#EA580C] bg-[#FFF0E5] text-[#C2410C]"
                  : "border-[#E6D6C5] bg-[#FFFDFB] text-[#574C43]"
              }`}
            >
              {openOnly ? "Open Only ✓" : "Show All"}
            </button>
          </div>
        </div>

        {/* Cuisine + Diet Chips */}
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setCuisine("")}
            className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
              cuisine === ""
                ? "border-[#1E1B18] bg-[#1E1B18] text-white"
                : "border-[#E6D6C5] bg-[#FFFDFB] text-[#574C43] hover:border-[#EA580C]"
            }`}
          >
            All Cuisines
          </button>
          {CUISINES.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => setCuisine(cuisine === c ? "" : c)}
              className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
                cuisine === c
                  ? "border-[#EA580C] bg-[#EA580C] text-white"
                  : "border-[#E6D6C5] bg-[#FFFDFB] text-[#574C43] hover:border-[#EA580C]"
              }`}
            >
              {c}
            </button>
          ))}
          <span className="mx-1 hidden h-4 w-px bg-[#E6D6C5] sm:inline-block" />
          <button
            type="button"
            onClick={() => setVegOnly((v) => !v)}
            className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
              vegOnly
                ? "border-emerald-600 bg-emerald-50 text-emerald-700"
                : "border-[#E6D6C5] bg-[#FFFDFB] text-[#574C43]"
            }`}
          >
            Veg Only
          </button>
          <button
            type="button"
            onClick={() => setJainOnly((v) => !v)}
            className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
              jainOnly
                ? "border-emerald-600 bg-emerald-50 text-emerald-700"
                : "border-[#E6D6C5] bg-[#FFFDFB] text-[#574C43]"
            }`}
          >
            Jain Friendly
          </button>
        </div>
      </section>

      {/* Recommended for Profile */}
      {recommended.length > 0 && !query && !cuisine && (
        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-lg font-bold text-[#1E1B18]">
              Top Picks for You in {user?.city}
            </h2>
            <span className="text-xs text-[#7A6B5D]">
              Rated 4.2+ · Matches your profile
            </span>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {recommended.map((rest) => (
              <button
                key={`rec-${rest.id}`}
                type="button"
                onClick={() => onSelectRestaurant(rest.id)}
                className="flex flex-col justify-between rounded-2xl border border-[#EFE3D5] bg-white p-4 text-left shadow-xs transition hover:-translate-y-0.5 hover:border-[#EA580C]/50 hover:shadow-md"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="rounded-lg bg-[#FFF0E5] px-2 py-0.5 text-[11px] font-semibold text-[#C2410C]">
                      {rest.cuisine}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2 py-0.5 text-xs font-bold text-white">
                      <Star className="h-3 w-3 fill-current" />
                      {rest.rating.toFixed(1)}
                    </span>
                  </div>
                  <h3 className="mt-2.5 text-base font-bold text-[#1E1B18]">{rest.name}</h3>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-[#6B5E53]">
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5 text-[#EA580C]" />
                    {rest.estimated_eta_minutes ?? "—"} min
                  </span>
                  <span>{priceBandText(rest.price_band)}</span>
                </div>
              </button>
            ))}
          </div>
        </section>
      )}

      {/* Restaurant Grid */}
      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-bold text-[#1E1B18]">
            Restaurants {!loading && `(${restaurants.length})`}
          </h2>
        </div>

        {error && (
          <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((idx) => (
              <div
                key={idx}
                className="h-40 animate-pulse rounded-2xl border border-[#EFE3D5] bg-white p-5"
              />
            ))}
          </div>
        ) : restaurants.length === 0 ? (
          <div className="rounded-2xl border border-[#EFE3D5] bg-white p-10 text-center">
            <UtensilsCrossed className="mx-auto h-8 w-8 text-[#EA580C]" />
            <p className="mt-3 text-base font-semibold text-[#1E1B18]">
              No matching restaurants found
            </p>
            <p className="mt-1 text-sm text-[#6B5E53]">
              Try widening your price, city, or dietary filters—or ask Genie for alternatives.
            </p>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {restaurants.map((rest) => (
              <button
                key={rest.id}
                type="button"
                onClick={() => onSelectRestaurant(rest.id)}
                className={`flex flex-col justify-between rounded-2xl border bg-white p-5 text-left shadow-xs transition hover:-translate-y-0.5 hover:shadow-md ${
                  rest.is_open
                    ? "border-[#EFE3D5] hover:border-[#EA580C]/60"
                    : "border-[#E5DDD4] opacity-75"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="rounded-lg bg-[#FDF3E7] px-2.5 py-1 text-xs font-semibold text-[#9A3412]">
                      {rest.cuisine}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          rest.is_open
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-stone-100 text-stone-600"
                        }`}
                      >
                        {rest.is_open ? "Open" : "Closed"}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2 py-0.5 text-xs font-bold text-white">
                        <Star className="h-3 w-3 fill-current" />
                        {rest.rating.toFixed(1)}
                      </span>
                    </div>
                  </div>

                  <h3 className="mt-3 text-lg font-bold text-[#1E1B18]">{rest.name}</h3>
                  <p className="mt-1 flex items-center gap-1 text-xs text-[#7A6B5D]">
                    <MapPin className="h-3.5 w-3.5 text-[#EA580C]" />
                    {rest.city} · Hours {rest.open_hours}
                  </p>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-[#F4EAE0] pt-3 text-xs font-medium text-[#574C43]">
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5 text-[#EA580C]" />
                    {rest.estimated_eta_minutes !== null
                      ? `${rest.estimated_eta_minutes} min`
                      : "—"}
                    {rest.distance_km !== null ? ` (${rest.distance_km} km)` : ""}
                  </span>
                  <span className="font-semibold text-[#1E1B18]">
                    {priceBandText(rest.price_band)}
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
