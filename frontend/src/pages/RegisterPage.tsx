import React, { useState } from "react";
import { AlertCircle, ArrowRight, Sparkles } from "lucide-react";
import { ALLERGENS, CITIES, DIETS } from "../constants/options";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../services/api";
import type { DietType } from "../types/api";

interface RegisterPageProps {
  onSwitchToLogin: () => void;
}

export function RegisterPage({ onSwitchToLogin }: RegisterPageProps) {
  const { register } = useAuth();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [address, setAddress] = useState("");
  const [city, setCity] = useState<string>("Bengaluru");
  const [diet, setDiet] = useState<DietType>("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState<string>("500");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggleAllergen = (value: string) => {
    setAllergens((prev) =>
      prev.includes(value) ? prev.filter((item) => item !== value) : [...prev, value],
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const parsedBudget = budget.trim() ? Number(budget) : null;
      await register({
        name: name.trim(),
        email: email.trim(),
        password,
        address: address.trim(),
        city,
        diet,
        allergens,
        default_budget: parsedBudget && parsedBudget > 0 ? parsedBudget : null,
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not complete registration.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#FDF8F3] px-4 py-10">
      <div className="w-full max-w-2xl rounded-3xl border border-[#EFE3D5] bg-white p-8 shadow-sm">
        <div className="mb-5 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#EA580C] text-white shadow-sm">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-[#1E1B18]">Create your Twiggy Genie profile</h1>
            <p className="text-xs text-[#6B5E53]">
              Your dietary and allergen settings are enforced on every order.
            </p>
          </div>
        </div>

        {error && (
          <div className="mb-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
                Full Name
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Aarav Sharma"
                className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2.5 text-sm outline-none focus:border-[#EA580C]"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
                Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="aarav@example.com"
                className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2.5 text-sm outline-none focus:border-[#EA580C]"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
                Password
              </label>
              <input
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 6 characters"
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
                placeholder="100 ft Road, Indiranagar"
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
                placeholder="500"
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
                      : "border-[#E6D6C5] bg-[#FFFDFB] text-[#574C43] hover:bg-[#FDF5EC]"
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
              Allergens to Exclude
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
                        : "border-[#E6D6C5] bg-[#FFFDFB] text-[#574C43] hover:border-[#EA580C]"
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
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#EA580C] px-4 py-3 text-sm font-semibold text-white shadow-xs transition hover:bg-[#C2410C] disabled:opacity-50"
          >
            {submitting ? "Creating account..." : "Create Account"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-[#6B5E53]">
          Already have an account?{" "}
          <button
            type="button"
            onClick={onSwitchToLogin}
            className="font-semibold text-[#C2410C] hover:underline"
          >
            Sign in
          </button>
        </p>
      </div>
    </div>
  );
}
