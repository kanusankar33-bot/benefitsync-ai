"use client";

import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { apiRequest } from "@/lib/api";

export default function SuperAdminPage() {
  const [overview, setOverview] = useState<any>(null);
  const [orgs, setOrgs] = useState<any[]>([]);
  const [flags, setFlags] = useState<any[]>([]);
  const [tickets, setTickets] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      const [ov, og, fl, tk] = await Promise.all([
        apiRequest("/admin/overview"),
        apiRequest("/admin/organizations"),
        apiRequest("/admin/feature-flags"),
        apiRequest("/admin/support-tickets"),
      ]);
      setOverview(ov);
      setOrgs(og);
      setFlags(fl);
      setTickets(tk);
    } catch (err: any) {
      setError(err.message);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function toggleOrgStatus(orgId: string, current: string) {
    const next = current === "active" ? "suspended" : "active";
    await apiRequest(`/admin/organizations/${orgId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: next }),
    });
    await load();
  }

  async function toggleFlag(key: string, current: boolean) {
    await apiRequest(`/admin/feature-flags/${key}`, {
      method: "PATCH",
      body: JSON.stringify({ is_enabled: !current }),
    });
    await load();
  }

  if (error) {
    return <div className="p-6 rounded-xl bg-red-50 border border-red-200 text-sm text-red-700">{error}</div>;
  }
  if (!overview) return <div className="text-sm text-slate-500">Loading Platform Super Admin console...</div>;

  const rev = overview.revenue;
  const plat = overview.platform;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-amber-500" /> Platform Super Admin
          </h1>
          <p className="text-sm text-slate-500">SaaS revenue telemetry, tenant operations, feature flags, and escalated support (zero employee PII).</p>
        </div>
        <span className="px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-bold uppercase">
          System: {plat.system_health}
        </span>
      </div>

      {/* Revenue Metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: "Monthly Recurring Revenue", val: `$${rev.mrr_usd.toLocaleString()}`, sub: `Target: $${rev.mrr_target_usd.toLocaleString()}/mo` },
          { label: "Annual Recurring Revenue", val: `$${rev.arr_usd.toLocaleString()}`, sub: `ARPA: $${rev.arpa_usd}` },
          { label: "Active Subscribers / Trials", val: `${rev.active_subscribers} / ${rev.trial_accounts}`, sub: `Conversion: ${rev.conversion_rate_pct}%` },
          { label: "Churn / Failed Payments", val: `${rev.churn_rate_pct}% / ${rev.failed_payments}`, sub: `Total Orgs: ${plat.total_organizations}` },
        ].map((c) => (
          <div key={c.label} className="bg-slate-950 text-white rounded-xl p-4 shadow-sm">
            <div className="text-[11px] text-slate-400 font-medium">{c.label}</div>
            <div className="text-2xl font-bold text-emerald-400 mt-1">{c.val}</div>
            <div className="text-[11px] text-slate-400 mt-1">{c.sub}</div>
          </div>
        ))}
      </div>

      {/* Organizations Table */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <div className="px-5 py-3.5 border-b border-slate-200 font-bold text-sm text-slate-900">Tenant Organizations ({orgs.length})</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 border-b text-slate-500 uppercase">
            <tr>
              <th className="px-4 py-3">Organization</th>
              <th className="px-4 py-3">Plan / Sub</th>
              <th className="px-4 py-3">MRR</th>
              <th className="px-4 py-3">Groups / Employees</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {orgs.map((o) => (
              <tr key={o.id}>
                <td className="px-4 py-3 font-semibold text-slate-900">{o.name}<div className="font-normal text-slate-400">{o.contact_email}</div></td>
                <td className="px-4 py-3 capitalize">{o.plan_tier.replace("_", " ")} · <strong>{o.subscription_status}</strong></td>
                <td className="px-4 py-3 font-semibold">${o.mrr_usd}</td>
                <td className="px-4 py-3">{o.employer_groups_count} groups · {o.employees_count} emps</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full font-semibold ${o.status === "active" ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"}`}>
                    {o.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-right">
                  <button onClick={() => toggleOrgStatus(o.id, o.status)} className="px-2.5 py-1 rounded-lg border border-slate-300 font-semibold hover:bg-slate-50">
                    {o.status === "active" ? "Suspend" : "Reactivate"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Feature Flags & Support Tickets */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h3 className="font-bold text-sm text-slate-900">Platform Feature Flags</h3>
          {flags.map((f) => (
            <div key={f.key} className="flex items-center justify-between py-2 border-b border-slate-100 last:border-0">
              <div>
                <div className="text-xs font-bold text-slate-900">{f.name}</div>
                <div className="text-[11px] text-slate-500">{f.description}</div>
              </div>
              <button
                onClick={() => toggleFlag(f.key, f.is_enabled)}
                className={`px-3 py-1 rounded-full text-xs font-semibold ${f.is_enabled ? "bg-emerald-100 text-emerald-700" : "bg-slate-200 text-slate-600"}`}
              >
                {f.is_enabled ? "ON" : "OFF"}
              </button>
            </div>
          ))}
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h3 className="font-bold text-sm text-slate-900">Support &amp; Escalation Queue ({tickets.length})</h3>
          {tickets.map((t) => (
            <div key={t.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs">
              <div className="flex justify-between font-bold text-slate-900">
                <span>{t.subject}</span>
                <span className="uppercase text-[10px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-800">{t.status}</span>
              </div>
              <p className="text-slate-600 mt-1">{t.description}</p>
            </div>
          ))}
          {tickets.length === 0 && <div className="text-xs text-slate-400">No open support tickets.</div>}
        </div>
      </div>
    </div>
  );
}
