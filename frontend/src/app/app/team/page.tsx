"use client";

import { useEffect, useState } from "react";
import { UserPlus } from "lucide-react";
import { apiRequest } from "@/lib/api";

const ROLES = [
  { key: "agency_owner", label: "Agency Owner" },
  { key: "agency_admin", label: "Agency Administrator" },
  { key: "benefits_manager", label: "Benefits Manager" },
  { key: "data_analyst", label: "Data Analyst" },
  { key: "read_only", label: "Read-Only User" },
];

export default function TeamPage() {
  const [members, setMembers] = useState<any[]>([]);
  const [invites, setInvites] = useState<any[]>([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("benefits_manager");
  const [msg, setMsg] = useState<string | null>(null);

  async function load() {
    const [m, i] = await Promise.all([
      apiRequest("/organizations/members"),
      apiRequest("/organizations/invitations"),
    ]);
    setMembers(m);
    setInvites(i);
  }

  useEffect(() => {
    load();
  }, []);

  async function sendInvite(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      const res = await apiRequest("/organizations/invitations", {
        method: "POST",
        body: JSON.stringify({ email, role }),
      });
      setEmail("");
      setMsg(`Invitation created for ${res.email}. Token: ${res.token}`);
      await load();
    } catch (err: any) {
      setMsg(err.message);
    }
  }

  async function changeRole(memberId: string, newRole: string) {
    await apiRequest(`/organizations/members/${memberId}`, {
      method: "PATCH",
      body: JSON.stringify({ role: newRole }),
    });
    await load();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Team &amp; Role-Based Access Control</h1>
        <p className="text-sm text-slate-500">Invite agency staff and assign least-privilege RBAC permissions.</p>
      </div>

      {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">{msg}</div>}

      <form onSubmit={sendInvite} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-wrap gap-3 items-end">
        <div className="flex-1 min-w-[220px]">
          <label className="block text-xs font-semibold text-slate-700 mb-1">Invite Teammate by Email</label>
          <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="analyst@youragency.com" className="w-full px-3 py-2 rounded-lg border text-sm" />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Role</label>
          <select value={role} onChange={(e) => setRole(e.target.value)} className="px-3 py-2 rounded-lg border text-sm bg-white">
            {ROLES.map((r) => <option key={r.key} value={r.key}>{r.label}</option>)}
          </select>
        </div>
        <button type="submit" className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold">
          <UserPlus className="w-4 h-4" /> Send Invite
        </button>
      </form>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <div className="px-5 py-3.5 border-b border-slate-200 font-bold text-sm text-slate-900">Active Members ({members.length})</div>
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Email</th>
              <th className="px-4 py-3">Role</th>
              <th className="px-4 py-3">Joined</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {members.map((m) => (
              <tr key={m.id}>
                <td className="px-4 py-3 font-semibold text-slate-900">{m.first_name} {m.last_name}</td>
                <td className="px-4 py-3 text-xs text-slate-600">{m.email}</td>
                <td className="px-4 py-3">
                  <select value={m.role} onChange={(e) => changeRole(m.id, e.target.value)} className="px-2.5 py-1 rounded-lg border text-xs bg-white">
                    {ROLES.map((r) => <option key={r.key} value={r.key}>{r.label}</option>)}
                  </select>
                </td>
                <td className="px-4 py-3 text-xs text-slate-500">{new Date(m.joined_at).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {invites.length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="font-bold text-sm text-slate-900 mb-3">Pending Invitations</h3>
          <div className="space-y-2 text-xs">
            {invites.map((inv) => (
              <div key={inv.id} className="flex justify-between items-center py-2 border-b border-slate-100 last:border-0">
                <span><strong>{inv.email}</strong> ({inv.role})</span>
                <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-semibold">{inv.status}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
