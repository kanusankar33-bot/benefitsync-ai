"use client";

import { useEffect, useState } from "react";
import { Building2, Plus, Search, Trash2 } from "lucide-react";
import { apiRequest } from "@/lib/api";

export default function EmployersPage() {
  const [employers, setEmployers] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    name: "",
    employer_code: "",
    tax_id: "",
    city: "",
    state: "",
    contact_name: "",
    contact_email: "",
    expected_employee_count: 50,
    renewal_date: "",
  });

  async function load() {
    const q = search ? `?search=${encodeURIComponent(search)}` : "";
    const data = await apiRequest(`/employers${q}`);
    setEmployers(data);
  }

  useEffect(() => {
    load();
  }, [search]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/employers", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          expected_employee_count: Number(form.expected_employee_count) || 0,
          renewal_date: form.renewal_date || null,
        }),
      });
      setShowModal(false);
      setForm({ name: "", employer_code: "", tax_id: "", city: "", state: "", contact_name: "", contact_email: "", expected_employee_count: 50, renewal_date: "" });
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function handleDelete(id: string) {
    if (!confirm("Delete this employer group and all associated records?")) return;
    await apiRequest(`/employers/${id}`, { method: "DELETE" });
    await load();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Employer Groups</h1>
          <p className="text-sm text-slate-500">Manage client employers, renewal dates, benefit plans, and import history.</p>
        </div>
        <button
          onClick={() => setShowModal(true)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
        >
          <Plus className="w-4 h-4" /> Add Employer Group
        </button>
      </div>

      <div className="relative max-w-sm">
        <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search employer name or code..."
          className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 bg-white text-sm"
        />
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Employer</th>
              <th className="px-4 py-3">Code</th>
              <th className="px-4 py-3">Tax ID</th>
              <th className="px-4 py-3">Employees</th>
              <th className="px-4 py-3">Plans / Imports</th>
              <th className="px-4 py-3">Renewal</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {employers.map((eg) => (
              <tr key={eg.id} className="hover:bg-slate-50/60">
                <td className="px-4 py-3 font-semibold text-slate-900">
                  <div className="flex items-center gap-2">
                    <Building2 className="w-4 h-4 text-emerald-600" />
                    <div>
                      <div>{eg.name}</div>
                      <div className="text-xs font-normal text-slate-400">{eg.contact_name || eg.city || "—"}</div>
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3 font-mono text-xs text-slate-700">{eg.employer_code}</td>
                <td className="px-4 py-3 font-mono text-xs text-slate-500">{eg.tax_id_masked || "—"}</td>
                <td className="px-4 py-3">{eg.actual_employee_count} <span className="text-xs text-slate-400">/ {eg.expected_employee_count}</span></td>
                <td className="px-4 py-3 text-xs text-slate-600">{eg.benefit_plans_count} plans · {eg.imports_count} imports</td>
                <td className="px-4 py-3 text-xs text-slate-600">{eg.renewal_date || "—"}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${eg.status === "active" ? "bg-emerald-100 text-emerald-700" : "bg-slate-200 text-slate-600"}`}>
                    {eg.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-right">
                  <button onClick={() => handleDelete(eg.id)} className="text-slate-400 hover:text-red-600 p-1" title="Delete">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
            {employers.length === 0 && (
              <tr>
                <td colSpan={8} className="px-4 py-10 text-center text-sm text-slate-400">
                  No employer groups found. Add your first employer client to begin.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {showModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl">
            <h2 className="text-lg font-bold text-slate-900">New Employer Group</h2>
            <form onSubmit={handleCreate} className="mt-4 space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Employer Name *</label>
                  <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Employer Code *</label>
                  <input required value={form.employer_code} onChange={(e) => setForm({ ...form, employer_code: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm uppercase" placeholder="ACME-001" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Tax ID / EIN (Encrypted)</label>
                  <input value={form.tax_id} onChange={(e) => setForm({ ...form, tax_id: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" placeholder="12-3456789" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Renewal Date</label>
                  <input type="date" value={form.renewal_date} onChange={(e) => setForm({ ...form, renewal_date: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Primary Contact</label>
                  <input value={form.contact_name} onChange={(e) => setForm({ ...form, contact_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Contact Email</label>
                  <input type="email" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
                </div>
              </div>
              {error && <div className="p-2.5 rounded-lg bg-red-50 text-xs text-red-700">{error}</div>}
              <div className="flex justify-end gap-2 pt-3">
                <button type="button" onClick={() => setShowModal(false)} className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold">Create Employer</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
