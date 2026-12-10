"use client";

import Link from "next/link";
import { useState } from "react";
import { BrandLogo } from "@/components/BrandLogo";
import { apiRequest } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [step, setStep] = useState<"request" | "confirm" | "done">("request");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleRequest(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const res = await apiRequest("/auth/password-reset/request", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setMsg(res.message);
      if (res.reset_token_dev) setToken(res.reset_token_dev);
      setStep("confirm");
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function handleConfirm(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/auth/password-reset/confirm", {
        method: "POST",
        body: JSON.stringify({ token, new_password: newPassword }),
      });
      setStep("done");
    } catch (err: any) {
      setError(err.message);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center py-12 px-4">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center mb-8">
        <Link href="/"><BrandLogo /></Link>
        <h1 className="mt-5 text-2xl font-bold text-slate-900">Password Recovery</h1>
      </div>

      <div className="sm:mx-auto sm:w-full sm:max-w-md bg-white rounded-2xl border border-slate-200 p-8 shadow-sm">
        {step === "request" && (
          <form onSubmit={handleRequest} className="space-y-4">
            <label className="block text-xs font-semibold text-slate-700">Account Email</label>
            <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm" />
            {error && <p className="text-xs text-red-600">{error}</p>}
            <button type="submit" className="w-full py-2.5 rounded-xl bg-slate-900 text-white font-semibold text-sm">
              Generate Recovery Token
            </button>
          </form>
        )}

        {step === "confirm" && (
          <form onSubmit={handleConfirm} className="space-y-4">
            {msg && <p className="text-xs text-emerald-700 bg-emerald-50 p-3 rounded-lg">{msg}</p>}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Recovery Token</label>
              <input required value={token} onChange={(e) => setToken(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm font-mono" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">New Password</label>
              <input required minLength={8} type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
            </div>
            {error && <p className="text-xs text-red-600">{error}</p>}
            <button type="submit" className="w-full py-2.5 rounded-xl bg-emerald-600 text-white font-semibold text-sm">
              Reset Password
            </button>
          </form>
        )}

        {step === "done" && (
          <div className="text-center space-y-4">
            <p className="text-sm text-emerald-700 font-medium">Your password has been updated.</p>
            <Link href="/login" className="inline-block px-5 py-2.5 rounded-xl bg-slate-900 text-white text-sm font-semibold">
              Return to Sign In
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
