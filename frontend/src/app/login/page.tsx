"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { BrandLogo } from "@/components/BrandLogo";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function LoginPage() {
  const router = useRouter();
  const { loginWithTokens } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          mfa_code: needsMfa ? mfaCode : undefined,
        }),
      });
      loginWithTokens(data.access_token, data.refresh_token, data.user, data.organization);
      router.push("/app");
    } catch (err: any) {
      if (err.message === "MFA_REQUIRED") {
        setNeedsMfa(true);
        setError("Enter the 6-digit code from your authenticator app.");
      } else {
        setError(err.message || "Login failed");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center mb-8">
        <Link href="/" className="inline-block">
          <BrandLogo />
        </Link>
        <h1 className="mt-5 text-2xl font-bold text-slate-900">Sign in to your agency workspace</h1>
        <p className="mt-1 text-sm text-slate-600">
          Or{" "}
          <Link href="/register" className="font-semibold text-emerald-600 hover:text-emerald-700">
            start your 14-day free trial
          </Link>
        </p>
      </div>

      <div className="sm:mx-auto sm:w-full sm:max-w-md bg-white rounded-2xl border border-slate-200 p-8 shadow-sm">
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Work Email</label>
            <input
              required
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
              placeholder="you@agency.com"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="block text-xs font-semibold text-slate-700">Password</label>
              <Link href="/forgot-password" className="text-xs font-medium text-emerald-600 hover:underline">
                Forgot password?
              </Link>
            </div>
            <input
              required
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
              placeholder="••••••••"
            />
          </div>

          {needsMfa && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Authenticator MFA Code</label>
              <input
                required
                value={mfaCode}
                onChange={(e) => setMfaCode(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm font-mono tracking-widest"
                placeholder="123456"
              />
            </div>
          )}

          {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}

          <button
            disabled={loading}
            type="submit"
            className="w-full py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-semibold text-sm disabled:opacity-60"
          >
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-slate-100">
          <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2.5">Synthetic Demo Accounts</p>
          <div className="grid grid-cols-1 gap-2">
            <button
              type="button"
              onClick={() => {
                setEmail("admin@benefitsync.ai");
                setPassword("AdminPass123!");
              }}
              className="text-left p-2.5 rounded-lg border border-slate-200 hover:border-emerald-400 hover:bg-emerald-50/40 transition-colors"
            >
              <div className="text-xs font-semibold text-slate-900">Meridian Benefits Partners (Agency Plus + Super Admin)</div>
              <div className="text-[11px] text-slate-500 font-mono">admin@benefitsync.ai / AdminPass123!</div>
            </button>
            <button
              type="button"
              onClick={() => {
                setEmail("sarah@summitadvisors.example");
                setPassword("AgencyPass123!");
              }}
              className="text-left p-2.5 rounded-lg border border-slate-200 hover:border-emerald-400 hover:bg-emerald-50/40 transition-colors"
            >
              <div className="text-xs font-semibold text-slate-900">Summit Group Advisors (Isolated Tenant — Professional)</div>
              <div className="text-[11px] text-slate-500 font-mono">sarah@summitadvisors.example / AgencyPass123!</div>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
