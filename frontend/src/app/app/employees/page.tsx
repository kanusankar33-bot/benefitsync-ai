"use client";

import { useEffect, useState } from "react";
import { Plus, Search, Users } from "lucide-react";
import { apiRequest } from "@/lib/api";

export default function EmployeesPage() {
  const [employees, setEmployees] = useState<any[]>([]);
  const [employers, setEmployers] = useState<any[]>([]);
  const [employerId, setEmployerId] = useState("");
  const [search, setSearch] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    employer_group_id: "",
    employee_code: "",
    first_name: "",
    last_name: "",
    work_email: "",
    date_of_birth: "",
    hire_date: "",
    employment_status: "active",
    department: "",
    job_title: "",
  });

  async function load() {
    const params = new URLSearchParams();
    if (employerId) params.set("employer_group_id", employerId);
    if (search) params.set("search", search);
    const [emps, egs] = await Promise.all([
      apiRequest(`/employees?${params.toString()}`),
      apiRequest("/employers"),
    ]);
    setEmployees(emps);
    setEmployers(egs);
    if (!form.employer_group_id && egs.length > 0) {
      setForm((prev) => ({ ...prev, employer_group_id: egs[0].id }));
    }
  }

  useEffect(() => {
    load();
  }, [employerId, search]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/employees", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          date_of_birth: form.date_of_birth || null,
          hire_date: form.hire_date || null,
        }),
      });
      setShowModal(false);
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Employee Census</h1>
          <p className="text-sm text-slate-500">Unified employee &amp; dependent directory across all employer groups.</p>
        </div>
        <button onClick={() => setShowModal(true)} className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold">
          <Plus className="w-4 h-4" /> Add Employee
        </button>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search ID, name, or email..." className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 bg-white text-sm" />
        </div>
        <select value={employerId} onChange={(e) => setEmployerId(e.target.value)} className="px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm">
          <option value="">All Employer Groups</option>
          {employers.map((eg) => (
            <option key={eg.id} value={eg.id}>{eg.name}</option>
          ))}
        </select>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Employee ID</th>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Employer Group</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Hire / Term</th>
              <th className="px-4 py-3">Work Email</th>
              <th className="px-4 py-3">Dependents</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {employees.map((emp) => (
              <tr key={emp.id} className="hover:bg-slate-50/60">
                <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-800">{emp.employee_code}</td>
                <td className="px-4 py-3 font-medium text-slate-900">
                  {emp.first_name} {emp.last_name}
                  <div className="text-xs text-slate-400">{emp.job_title || emp.department || "—"}</div>
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">{emp.employer_group_name}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${emp.employment_status === "active" ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"}`}>
                    {emp.employment_status}
                  </span>
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">{emp.hire_date || "—"}{emp.termination_date ? ` → ${emp.termination_date}` : ""}</td>
                <td className="px-4 py-3 text-xs text-slate-600">{emp.work_email || "—"}</td>
                <td className="px-4 py-3 text-xs text-slate-600">{emp.dependents?.length || 0}</td>
              </tr>
            ))}
            {employees.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-sm text-slate-400">
                  <Users className="w-6 h-6 mx-auto mb-2 text-slate-300" />
                  No employee records found. Upload a census file via the Import Wizard or add one manually.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {showModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl">
            <h2 className="text-lg font-bold text-slate-900">Add Employee Record</h2>
            <form onSubmit={handleCreate} className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Employer Group</label>
                <select required value={form.employer_group_id} onChange={(e) => setForm({ ...form, employer_group_id: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white">
                  {employers.map((eg) => <option key={eg.id} value={eg.id}>{eg.name}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Employee ID *</label>
                  <input required value={form.employee_code} onChange={(e) => setForm({ ...form, employee_code: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">First Name *</label>
                  <input required value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Last Name *</label>
                  <input required value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Work Email</label>
                  <input type="email" value={form.work_email} onChange={(e) => setForm({ ...form, work_email: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Status</label>
                  <select value={form.employment_status} onChange={(e) => setForm({ ...form, employment_status: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white">
                    <option value="active">Active</option>
                    <option value="terminated">Terminated</option>
                    <option value="leave">Leave</option>
                    <option value="cobra">COBRA</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Date of Birth</label>
                  <input type="date" value={form.date_of_birth} onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Hire Date</label>
                  <input type="date" value={form.hire_date} onChange={(e) => setForm({ ...form, hire_date: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
                </div>
              </div>
              {error && <div className="p-2.5 rounded-lg bg-red-50 text-xs text-red-700">{error}</div>}
              <div className="flex justify-end gap-2 pt-3">
                <button type="button" onClick={() => setShowModal(false)} className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold">Save Employee</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
