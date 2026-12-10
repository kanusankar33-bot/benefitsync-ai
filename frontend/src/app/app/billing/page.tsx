"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, CreditCard } from "lucide-react";
import { apiRequest } from "@/lib/api";

export default function BillingPage() {
  const [data, setData] = useState<any>(null);
  const [interval, setInterval] = useState<"monthly" | "annual">("monthly");
  const [msg, setMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function load() {
    const res = await apiRequest("/billing/summary");
    setData(res);
  }

  useEffect(() => {
    load();
  }, []);

  async function selectPlan(planTier: string) {
    setLoading(true);
    setMsg(null);
    try {
      const res = await apiRequest("/billing/checkout", {
        method: "POST",
        body: JSON.stringify({ plan_tier: planTier, billing_interval: interval }),
      });
      if (res.mode === "stripe_live_or_test" && res.checkout_url) {
        window.location.href = res.checkout_url;
      } else {
        setMsg(`Plan updated to ${planTier.replace("_", " ").toUpperCase()} (${interval}) in local test mode.`);
        await load();
      }
    } catch (err: any) {
      setMsg(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleCancel() {
    if (!confirm("Schedule subscription cancellation at end of the current period?")) return;
    const res = await apiRequest("/billing/cancel", { method: "POST" });
    setMsg(res.message);
    await load();
  }

  if (!data) return <div className="text-sm text-slate-500">Loading billing details...</div>;

  const sub = data.subscription;
  const usage = data.usage;
  const egPct = Math.min(100, Math.round((usage.employer_groups_count / Math.max(usage.employer_groups_limit, 1)) * 100));
  const empPct = Math.min(100, Math.round((usage.employees_count / Math.max(usage.employees_limit, 1)) * 100));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Subscription &amp; Billing</h1>
          <p className="text-sm text-slate-500">Stripe-powered subscription management with backend-enforced plan quotas.</p>
        </div>
        <div className="inline-flex bg-slate-200/70 p-1 rounded-xl text-xs font-semibold">
          <button onClick={() => setInterval("monthly")} className={`px-3.5 py-1.5 rounded-lg ${interval === "monthly" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"}`}>Monthly</button>
          <button onClick={() => setInterval("annual")} className={`px-3.5 py-1.5 rounded-lg ${interval === "annual" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"}`}>Annual (Save 17%)</button>
        </div>
      </div>

      {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">{msg}</div>}

      {/* Current Plan & Usage */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-slate-950 text-white rounded-2xl p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-slate-400 font-semibold">Current Plan</span>
            <span className="px-2.5 py-0.5 rounded-full bg-emerald-500 text-slate-950 text-[11px] font-bold uppercase">{sub.status}</span>
          </div>
          <div className="text-2xl font-bold mt-2">{sub.plan_name}</div>
          <div className="text-3xl font-extrabold text-emerald-400 mt-1">${sub.monthly_price_usd}<span className="text-xs font-normal text-slate-400">/mo</span></div>
          <div className="mt-4 text-xs text-slate-400">
            Billing Period Ends: {sub.current_period_end ? new Date(sub.current_period_end).toLocaleDateString() : "—"}
          </div>
          {!sub.cancel_at_period_end && (
            <button onClick={handleCancel} className="mt-5 text-xs text-red-400 hover:text-red-300 font-semibold">
              Cancel Subscription
            </button>
          )}
        </div>

        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2"><CreditCard className="w-4 h-4 text-emerald-600" /> Current Plan Usage</h2>
          <div>
            <div className="flex justify-between text-xs font-semibold mb-1.5">
              <span>Employer Groups</span>
              <span>{usage.employer_groups_count} / {usage.employer_groups_limit}</span>
            </div>
            <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
              <div className="h-full bg-emerald-500 rounded-full" style={{ width: `${egPct}%` }} />
            </div>
          </div>
          <div>
            <div className="flex justify-between text-xs font-semibold mb-1.5">
              <span>Employee Records</span>
              <span>{usage.employees_count.toLocaleString()} / {usage.employees_limit.toLocaleString()}</span>
            </div>
            <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
              <div className="h-full bg-slate-900 rounded-full" style={{ width: `${empPct}%` }} />
            </div>
          </div>
        </div>
      </div>

      {/* Plans Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {data.plans.map((p: any) => {
          const isCurrent = sub.plan_tier === p.tier;
          const displayPrice = interval === "annual" ? Math.round(p.annual_price_cents / 1200) : p.monthly_price_cents / 100;
          return (
            <div key={p.tier} className={`bg-white rounded-2xl border p-6 flex flex-col justify-between ${isCurrent ? "border-emerald-500 ring-1 ring-emerald-500" : "border-slate-200"}`}>
              <div>
                <h3 className="font-bold text-slate-900">{p.name}</h3>
                <div className="text-3xl font-extrabold text-slate-900 mt-2">${displayPrice}<span className="text-xs font-normal text-slate-500">/mo</span></div>
                <ul className="mt-4 space-y-2 text-xs text-slate-600">
                  {p.highlights.map((h: string) => (
                    <li key={h} className="flex items-center gap-2"><CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" /> {h}</li>
                  ))}
                </ul>
              </div>
              <button
                disabled={loading || isCurrent}
                onClick={() => selectPlan(p.tier)}
                className={`mt-6 w-full py-2.5 rounded-xl text-xs font-semibold ${isCurrent ? "bg-slate-100 text-slate-500" : "bg-slate-900 hover:bg-slate-800 text-white"}`}
              >
                {isCurrent ? "Current Plan" : `Switch to ${p.name}`}
              </button>
            </div>
          );
        })}
      </div>

      {/* Invoices */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <div className="px-5 py-3.5 border-b border-slate-200 font-bold text-sm text-slate-900">Billing History &amp; Invoices</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase">
            <tr>
              <th className="px-4 py-3">Invoice #</th>
              <th className="px-4 py-3">Plan</th>
              <th className="px-4 py-3">Amount</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Date</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data.invoices.map((inv: any) => (
              <tr key={inv.id}>
                <td className="px-4 py-3 font-mono font-semibold">{inv.invoice_number}</td>
                <td className="px-4 py-3 capitalize">{inv.plan_tier.replace("_", " ")}</td>
                <td className="px-4 py-3 font-semibold">${inv.amount_usd.toFixed(2)}</td>
                <td className="px-4 py-3"><span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-700 font-semibold">{inv.status}</span></td>
                <td className="px-4 py-3 text-slate-500">{new Date(inv.created_at).toLocaleDateString()}</td>
              </tr>
            ))}
            {data.invoices.length === 0 && (
              <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-400">No invoices yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
