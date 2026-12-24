import React, { useState } from "react";
import { CheckCircle2, Save } from "lucide-react";
import { ALLERGENS, CITIES, DIETS } from "../constants/options";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../services/api";
import type { DietType } from "../types/api";

export function ProfilePage() {
  const { user, updateProfile } = useAuth();
  const [name, setName] = useState(user?.name || "");
  const [address, setAddress] = useState(user?.address || "");
  const [city, setCity] = useState(user?.city || "Bengaluru");
  const [diet, setDiet] = useState<DietType>(user?.diet || "veg");
  const [allergens, setAllergens] = useState<string[]>(user?.allergens || []);
  const [budget, setBudget] = useState(user?.default_budget ? String(user.default_budget) : "");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!user) return null;

  const toggleAllergen = (value: string) => {
    setAllergens((prev) =>
      prev.includes(value) ? prev.filter((item) => item !== value) : [...prev, value],
    );
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      const parsedBudget = budget.trim() ? Number(budget) : null;
      await updateProfile({
        name: name.trim(),
        address: address.trim(),
        city,
        diet,
        allergens,
        default_budget: parsedBudget && parsedBudget > 0 ? parsedBudget : undefined,
      });
      setSavedMsg("Profile updated. Guardrails and Genie AI now use your new settings.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save profile.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-6 sm:px-6">
      <div className="rounded-3xl border border-[#EFE3D5] bg-white p-6 shadow-xs sm:p-8">
        <h1 className="text-2xl font-bold text-[#1E1B18]">My Profile &amp; Dietary Guardrails</h1>
        <p className="mt-1 text-sm text-[#6B5E53]">
          Signed in as <span className="font-semibold text-[#1E1B18]">{user.email}</span>
        </p>

        {savedMsg && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{savedMsg}</span>
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSave} className="mt-6 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
                Name
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2.5 text-sm outline-none focus:border-[#EA580C]"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
                City
              </label>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2.5 text-sm outline-none focus:border-[#EA580C]"
              >
                {CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
                Delivery Address
              </label>
              <input
                type="text"
                required
                minLength={3}
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2.5 text-sm outline-none focus:border-[#EA580C]"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
                Default Budget (₹)
              </label>
              <input
                type="number"
                min={50}
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2.5 text-sm outline-none focus:border-[#EA580C]"
              />
            </div>
          </div>

          <div>
            <label className="mb-2 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
              Dietary Preference
            </label>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              {DIETS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => setDiet(option.value)}
                  className={`rounded-xl border px-3 py-2 text-left transition ${
                    diet === option.value
                      ? "border-[#EA580C] bg-[#FFF0E5] text-[#9A3412]"
                      : "border-[#E6D6C5] bg-[#FFFDFB] text-[#574C43]"
                  }`}
                >
                  <div className="text-sm font-semibold">{option.label}</div>
                  <div className="text-[11px] opacity-80">{option.desc}</div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-2 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
              Allergens
            </label>
            <div className="flex flex-wrap gap-2">
              {ALLERGENS.map((item) => {
                const selected = allergens.includes(item.value);
                return (
                  <button
                    key={item.value}
                    type="button"
                    onClick={() => toggleAllergen(item.value)}
                    className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
                      selected
                        ? "border-[#EA580C] bg-[#EA580C] text-white"
                        : "border-[#E6D6C5] bg-[#FFFDFB] text-[#574C43]"
                    }`}
                  >
                    {item.label}
                  </button>
                );
              })}
            </div>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#EA580C] px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-[#C2410C] disabled:opacity-50"
          >
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Save Profile"}
          </button>
        </form>
      </div>
    </div>
  );
}
