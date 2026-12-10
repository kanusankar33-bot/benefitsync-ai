"use client";

import { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { apiRequest } from "@/lib/api";

export default function BenefitsPage() {
  const [tab, setTab] = useState<"enrollments" | "plans" | "carriers">("enrollments");
  const [enrollments, setEnrollments] = useState<any[]>([]);
  const [plans, setPlans] = useState<any[]>([]);
  const [carriers, setCarriers] = useState<any[]>([]);
  const [employers, setEmployers] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [showPlanModal, setShowPlanModal] = useState(false);
  const [planForm, setPlanForm] = useState({
    employer_group_id: "",
    benefit_category: "medical",
    plan_name: "",
    carrier_name: "",
    employer_contribution_default: "500",
  });

  async function load() {
    const [enrs, pls, crs, egs, cats] = await Promise.all([
      apiRequest("/benefits/enrollments"),
      apiRequest("/benefits/plans"),
      apiRequest("/benefits/carriers"),
      apiRequest("/employers"),
      apiRequest("/benefits/categories"),
    ]);
    setEnrollments(enrs);
    setPlans(pls);
    setCarriers(crs);
    setEmployers(egs);
    setCategories(cats);
    if (!planForm.employer_group_id && egs.length > 0) {
      setPlanForm((p) => ({ ...p, employer_group_id: egs[0].id }));
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function createPlan(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest("/benefits/plans", { method: "POST", body: JSON.stringify(planForm) });
    setShowPlanModal(false);
    await load();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Benefits &amp; Enrollments</h1>
          <p className="text-sm text-slate-500">16 benefit lines including Medical, Dental, Vision, Life, Disability, HSA/FSA, and Voluntary.</p>
        </div>
        <button onClick={() => setShowPlanModal(true)} className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold">
          <Plus className="w-4 h-4" /> Add Benefit Plan
        </button>
      </div>

      <div className="flex gap-2 border-b border-slate-200 pb-2">
        {[
          { id: "enrollments", label: `Enrollments (${enrollments.length})` },
          { id: "plans", label: `Benefit Plans (${plans.length})` },
          { id: "carriers", label: `Carriers (${carriers.length})` },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as any)}
            className={`px-4 py-1.5 rounded-lg text-xs font-semibold ${tab === t.id ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "enrollments" && (
        <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Employee ID</th>
                <th className="px-4 py-3">Employer</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Plan &amp; Carrier</th>
                <th className="px-4 py-3">Tier</th>
                <th className="px-4 py-3">EE / ER Contrib</th>
                <th className="px-4 py-3">Effective</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {enrollments.map((e) => (
                <tr key={e.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3 font-mono text-xs font-semibold">{e.employee_code}</td>
                  <td className="px-4 py-3 text-xs">{e.employer_group_name}</td>
                  <td className="px-4 py-3 text-xs capitalize">{e.benefit_category.replace(/_/g, " ")}</td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{e.plan_name}</div>
                    <div className="text-xs text-slate-400">{e.carrier_name || "—"}</div>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{e.coverage_tier}</td>
                  <td className="px-4 py-3 text-xs">${e.employee_contribution ?? 0} / ${e.employer_contribution ?? 0}</td>
                  <td className="px-4 py-3 text-xs">{e.effective_date || "—"}</td>
                  <td className="px-4 py-3">
                    <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-700">{e.enrollment_status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "plans" && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {plans.map((p) => (
            <div key={p.id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <div className="text-xs font-semibold uppercase text-emerald-600">{p.benefit_category.replace(/_/g, " ")}</div>
              <h3 className="font-bold text-slate-900 mt-1">{p.plan_name}</h3>
              <p className="text-xs text-slate-500 mt-0.5">{p.employer_group_name} · {p.carrier_name || "No carrier"}</p>
              <div className="mt-3 text-xs text-slate-600">Default ER Contrib: <strong>${p.employer_contribution_default ?? 0}</strong></div>
            </div>
          ))}
        </div>
      )}

      {tab === "carriers" && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {carriers.map((c) => (
            <div key={c.id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <h3 className="font-bold text-slate-900">{c.name}</h3>
              <div className="text-xs font-mono text-slate-500 mt-0.5">{c.carrier_code || "—"}</div>
              <div className="mt-3 flex flex-wrap gap-1">
                {(c.supported_categories || []).map((cat: string) => (
                  <span key={cat} className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 text-[11px]">{cat}</span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {showPlanModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl">
            <h2 className="text-lg font-bold text-slate-900">Add Benefit Plan</h2>
            <form onSubmit={createPlan} className="mt-4 space-y-3">
              <select required value={planForm.employer_group_id} onChange={(e) => setPlanForm({ ...planForm, employer_group_id: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white">
                {employers.map((eg) => <option key={eg.id} value={eg.id}>{eg.name}</option>)}
              </select>
              <select value={planForm.benefit_category} onChange={(e) => setPlanForm({ ...planForm, benefit_category: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white">
                {categories.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
              </select>
              <input required placeholder="Plan Name (e.g., Aetna PPO Gold)" value={planForm.plan_name} onChange={(e) => setPlanForm({ ...planForm, plan_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
              <input placeholder="Carrier Name" value={planForm.carrier_name} onChange={(e) => setPlanForm({ ...planForm, carrier_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowPlanModal(false)} className="px-4 py-2 rounded-lg border text-xs font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold">Save Plan</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
