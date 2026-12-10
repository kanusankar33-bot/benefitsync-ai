"use client";

import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function SettingsPage() {
  const { user, organization, refreshMe } = useAuth();
  const [aiEnabled, setAiEnabled] = useState(organization?.ai_enabled ?? true);
  const [retention, setRetention] = useState(organization?.data_retention_days ?? 365);
  const [mfaSecret, setMfaSecret] = useState<string | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [ticket, setTicket] = useState({ subject: "", category: "technical", description: "" });
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    apiRequest("/automation/audit-logs").then(setAuditLogs).catch(() => {});
  }, []);

  async function saveOrgSettings() {
    await apiRequest("/organizations/current", {
      method: "PATCH",
      body: JSON.stringify({ ai_enabled: aiEnabled, data_retention_days: Number(retention) }),
    });
    await refreshMe();
    setMsg("Organization security & AI preferences saved.");
  }

  async function startMfa() {
    const res = await apiRequest("/auth/mfa/setup", { method: "POST" });
    setMfaSecret(res.secret);
  }

  async function confirmMfa(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/auth/mfa/enable", { method: "POST", body: JSON.stringify({ code: mfaCode }) });
      setMfaSecret(null);
      setMfaCode("");
      await refreshMe();
      setMsg("TOTP Multi-Factor Authentication is now enabled.");
    } catch (err: any) {
      setMsg(err.message);
    }
  }

  async function submitTicket(e: React.FormEvent) {
    e.preventDefault();
    const res = await apiRequest("/automation/support-tickets", { method: "POST", body: JSON.stringify(ticket) });
    setTicket({ subject: "", category: "technical", description: "" });
    setMsg(
      res.requires_human_escalation
        ? "Support ticket submitted and automatically escalated to a human platform administrator."
        : "Support ticket submitted."
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Security, Privacy &amp; Audit Settings</h1>
        <p className="text-sm text-slate-500">Manage MFA, AI Assistant controls, data retention, support escalation, and audit logs.</p>
      </div>

      {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">{msg}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Org Privacy & AI Controls */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
          <h2 className="font-bold text-slate-900 text-sm">Organization AI &amp; Retention Controls</h2>
          <label className="flex items-center justify-between text-sm">
            <span>Enable BenefitSync AI Assistant</span>
            <input type="checkbox" checked={aiEnabled} onChange={(e) => setAiEnabled(e.target.checked)} className="w-4 h-4 accent-emerald-600" />
          </label>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Data Retention Window (Days)</label>
            <input type="number" value={retention} onChange={(e) => setRetention(Number(e.target.value))} className="w-full px-3 py-2 rounded-lg border text-sm" />
          </div>
          <button onClick={saveOrgSettings} className="px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold">
            Save Organization Settings
          </button>
        </div>

        {/* MFA */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
          <h2 className="font-bold text-slate-900 text-sm flex items-center gap-2"><ShieldCheck className="w-4 h-4 text-emerald-600" /> Multi-Factor Authentication (TOTP)</h2>
          <p className="text-xs text-slate-600">Status: <strong>{user?.mfa_enabled ? "Enabled" : "Not Enabled"}</strong></p>
          {!user?.mfa_enabled && !mfaSecret && (
            <button onClick={startMfa} className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold">
              Set Up Authenticator App
            </button>
          )}
          {mfaSecret && (
            <form onSubmit={confirmMfa} className="space-y-3">
              <div className="p-3 rounded-lg bg-slate-100 font-mono text-xs break-all">Secret Key: {mfaSecret}</div>
              <input required placeholder="Enter 6-digit code" value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} className="w-full px-3 py-2 rounded-lg border text-sm font-mono" />
              <button type="submit" className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold">Verify &amp; Enable MFA</button>
            </form>
          )}
        </div>
      </div>

      {/* Support Escalation */}
      <form onSubmit={submitTicket} className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-3">
        <h2 className="font-bold text-slate-900 text-sm">Support &amp; Human Escalation</h2>
        <p className="text-xs text-slate-500">Billing disputes, security incidents, and data-loss concerns are automatically escalated to a human administrator.</p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <input required placeholder="Subject" value={ticket.subject} onChange={(e) => setTicket({ ...ticket, subject: e.target.value })} className="px-3 py-2 rounded-lg border text-xs" />
          <select value={ticket.category} onChange={(e) => setTicket({ ...ticket, category: e.target.value })} className="px-3 py-2 rounded-lg border text-xs bg-white">
            <option value="technical">Technical Support</option>
            <option value="billing">Billing Dispute (Human Escalation)</option>
            <option value="security">Security Incident (Human Escalation)</option>
            <option value="data_loss">Data Loss Concern (Human Escalation)</option>
          </select>
        </div>
        <textarea required rows={3} placeholder="Describe the issue..." value={ticket.description} onChange={(e) => setTicket({ ...ticket, description: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-xs" />
        <button type="submit" className="px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold">Submit Support Ticket</button>
      </form>

      {/* Audit Logs */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <div className="px-5 py-3.5 border-b border-slate-200 font-bold text-sm text-slate-900">PII-Safe Security &amp; Audit Log</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 border-b text-slate-500 uppercase">
            <tr>
              <th className="px-4 py-2.5">Timestamp</th>
              <th className="px-4 py-2.5">Action</th>
              <th className="px-4 py-2.5">Resource</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5">IP</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {auditLogs.slice(0, 20).map((a) => (
              <tr key={a.id}>
                <td className="px-4 py-2.5 text-slate-500">{new Date(a.created_at).toLocaleString()}</td>
                <td className="px-4 py-2.5 font-mono font-semibold text-slate-800">{a.action}</td>
                <td className="px-4 py-2.5">{a.resource_type}</td>
                <td className="px-4 py-2.5">{a.status}</td>
                <td className="px-4 py-2.5 font-mono text-slate-500">{a.ip_address || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
