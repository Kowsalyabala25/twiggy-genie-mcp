import React, { useState } from "react";
import { AlertCircle, ArrowRight, Sparkles } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../services/api";

interface LoginPageProps {
  onSwitchToRegister: () => void;
}

export function LoginPage({ onSwitchToRegister }: LoginPageProps) {
  const { login, sessionMessage, clearSessionMessage } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    clearSessionMessage();
    setSubmitting(true);
    try {
      await login(email.trim(), password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#FDF8F3] px-4 py-10">
      <div className="w-full max-w-md rounded-3xl border border-[#EFE3D5] bg-white p-8 shadow-sm">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#EA580C] text-white shadow-sm">
            <Sparkles className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-[#1E1B18]">Twiggy Genie</h1>
            <p className="text-xs text-[#6B5E53]">AI-Powered Food Ordering</p>
          </div>
        </div>

        <h2 className="text-2xl font-bold text-[#1E1B18]">Welcome back</h2>
        <p className="mt-1 text-sm text-[#6B5E53]">
          Sign in to discover restaurants and order with Genie.
        </p>

        {sessionMessage && (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{sessionMessage}</span>
          </div>
        )}

        {error && (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
              Email
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2.5 text-sm text-[#1E1B18] outline-none focus:border-[#EA580C] focus:ring-2 focus:ring-[#EA580C]/15"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-[#574C43]">
              Password
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full rounded-xl border border-[#E6D6C5] bg-[#FFFDFB] px-3.5 py-2.5 text-sm text-[#1E1B18] outline-none focus:border-[#EA580C] focus:ring-2 focus:ring-[#EA580C]/15"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#EA580C] px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-[#C2410C] disabled:opacity-50"
          >
            {submitting ? "Signing in..." : "Sign In"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-[#6B5E53]">
          New to Twiggy Genie?{" "}
          <button
            type="button"
            onClick={onSwitchToRegister}
            className="font-semibold text-[#C2410C] hover:underline"
          >
            Create an account
          </button>
        </p>
      </div>
    </div>
  );
}
