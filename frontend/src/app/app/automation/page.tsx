"use client";

import { useEffect, useState } from "react";
import { Bell, Clock, Play, Plus, Server, Workflow } from "lucide-react";
import { apiRequest } from "@/lib/api";

export default function AutomationPage() {
  const [tab, setTab] = useState<"connectors" | "sftp" | "jobs" | "notifications">("connectors");
  const [connectors, setConnectors] = useState<any[]>([]);
  const [sftps, setSftps] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [employers, setEmployers] = useState<any[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [sftpForm, setSftpForm] = useState({ name: "", host: "", port: 22, username: "", password: "", remote_directory: "/outbound" });
  const [connForm, setConnForm] = useState({ name: "", connector_type: "payroll", provider: "adp", direction: "inbound" });

  async function load() {
    const [cs, sf, jb, nt, egs] = await Promise.all([
      apiRequest("/automation/connectors"),
      apiRequest("/automation/sftp"),
      apiRequest("/automation/jobs"),
      apiRequest("/automation/notifications"),
      apiRequest("/employers"),
    ]);
    setConnectors(cs);
    setSftps(sf);
    setJobs(jb);
    setNotifications(nt);
    setEmployers(egs);
  }

  useEffect(() => {
    load();
  }, []);

  async function addConnector(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest("/automation/connectors", { method: "POST", body: JSON.stringify(connForm) });
    setConnForm({ name: "", connector_type: "payroll", provider: "adp", direction: "inbound" });
    setStatusMsg("Data connector configured.");
    await load();
  }

  async function addSftp(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/automation/sftp", { method: "POST", body: JSON.stringify(sftpForm) });
      setSftpForm({ name: "", host: "", port: 22, username: "", password: "", remote_directory: "/outbound" });
      setStatusMsg("Encrypted SFTP connection saved. Password is encrypted at rest and never displayed.");
      await load();
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  }

  async function runJobNow(id: string) {
    const res = await apiRequest(`/automation/jobs/${id}/run`, { method: "POST" });
    setStatusMsg(`Job executed with status: ${res.status}`);
    await load();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">SFTP, Data Connectors &amp; Automation</h1>
        <p className="text-sm text-slate-500">Central data integration layer connecting SFTP, Payroll, HRIS, Carriers, and Enrollment platforms.</p>
      </div>

      {statusMsg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">{statusMsg}</div>}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {[
          { id: "connectors", label: `Data Connectors (${connectors.length})`, icon: Workflow },
          { id: "sftp", label: `Encrypted SFTP (${sftps.length})`, icon: Server },
          { id: "jobs", label: `Scheduled Jobs (${jobs.length})`, icon: Clock },
          { id: "notifications", label: `Notifications (${notifications.length})`, icon: Bell },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as any)}
            className={`inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-xs font-semibold ${tab === t.id ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}
          >
            <t.icon className="w-3.5 h-3.5" /> {t.label}
          </button>
        ))}
      </div>

      {tab === "connectors" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-4">
            {connectors.map((c) => (
              <div key={c.id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-bold uppercase text-emerald-600">{c.connector_type.replace(/_/g, " ")}</span>
                  <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[11px] font-semibold">{c.status}</span>
                </div>
                <h3 className="font-bold text-slate-900 mt-1.5">{c.name}</h3>
                <p className="text-xs text-slate-500 mt-0.5 uppercase">Provider: {c.provider} · {c.direction}</p>
              </div>
            ))}
          </div>

          <form onSubmit={addConnector} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3 h-fit">
            <h3 className="font-bold text-slate-900 text-sm flex items-center gap-1.5"><Plus className="w-4 h-4" /> Add Integration Connector</h3>
            <input required placeholder="Connector Name" value={connForm.name} onChange={(e) => setConnForm({ ...connForm, name: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-xs" />
            <select value={connForm.connector_type} onChange={(e) => setConnForm({ ...connForm, connector_type: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-xs bg-white">
              <option value="payroll">Payroll System</option>
              <option value="hris">HRIS Platform</option>
              <option value="enrollment_platform">Benefits Admin / Enrollment</option>
              <option value="carrier">Insurance Carrier</option>
              <option value="sftp">SFTP Feed</option>
            </select>
            <select value={connForm.provider} onChange={(e) => setConnForm({ ...connForm, provider: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-xs bg-white">
              <option value="adp">ADP Workforce Now</option>
              <option value="gusto">Gusto</option>
              <option value="workday">Workday</option>
              <option value="employee_navigator">Employee Navigator</option>
              <option value="ease">Ease</option>
              <option value="bswift">bswift</option>
              <option value="bcbs">BlueCross BlueShield</option>
              <option value="uhc">UnitedHealthcare</option>
            </select>
            <button type="submit" className="w-full py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold">Save Connector</button>
          </form>
        </div>
      )}

      {tab === "sftp" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-3">
            {sftps.map((s) => (
              <div key={s.id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h3 className="font-bold text-slate-900">{s.name}</h3>
                  <div className="text-xs text-slate-500 font-mono mt-0.5">{s.username}@{s.host}:{s.port}{s.remote_directory}</div>
                  <div className="text-[11px] text-emerald-700 mt-1">Credentials encrypted at rest · Status: {s.last_test_status || "untested"}</div>
                </div>
                <button
                  onClick={async () => {
                    const res = await apiRequest(`/automation/sftp/${s.id}/test`, { method: "POST" });
                    setStatusMsg(`SFTP Test (${s.host}): ${res.status}${res.error ? ` — ${res.error}` : ""}`);
                    await load();
                  }}
                  className="px-3.5 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50"
                >
                  Test Connection
                </button>
              </div>
            ))}
          </div>

          <form onSubmit={addSftp} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3 h-fit">
            <h3 className="font-bold text-slate-900 text-sm">Add Encrypted SFTP</h3>
            <input required placeholder="Connection Name" value={sftpForm.name} onChange={(e) => setSftpForm({ ...sftpForm, name: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-xs" />
            <input required placeholder="Host (sftp.carrier.com)" value={sftpForm.host} onChange={(e) => setSftpForm({ ...sftpForm, host: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-xs" />
            <div className="grid grid-cols-2 gap-2">
              <input required placeholder="Username" value={sftpForm.username} onChange={(e) => setSftpForm({ ...sftpForm, username: e.target.value })} className="px-3 py-2 rounded-lg border text-xs" />
              <input type="password" placeholder="Password (Encrypted)" value={sftpForm.password} onChange={(e) => setSftpForm({ ...sftpForm, password: e.target.value })} className="px-3 py-2 rounded-lg border text-xs" />
            </div>
            <input placeholder="Remote Directory" value={sftpForm.remote_directory} onChange={(e) => setSftpForm({ ...sftpForm, remote_directory: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-xs" />
            <button type="submit" className="w-full py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold">Encrypt &amp; Save SFTP</button>
          </form>
        </div>
      )}

      {tab === "jobs" && (
        <div className="space-y-3">
          {jobs.map((j) => (
            <div key={j.id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex items-center justify-between">
              <div>
                <h3 className="font-bold text-slate-900 text-sm">{j.name}</h3>
                <div className="text-xs text-slate-500">Type: {j.job_type} · Cron: <span className="font-mono">{j.cron_schedule}</span> · Status: <strong>{j.status}</strong></div>
              </div>
              <button onClick={() => runJobNow(j.id)} className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold">
                <Play className="w-3.5 h-3.5" /> Run Now
              </button>
            </div>
          ))}
        </div>
      )}

      {tab === "notifications" && (
        <div className="space-y-2.5">
          {notifications.map((n) => (
            <div key={n.id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="font-bold text-sm text-slate-900">{n.title}</span>
                <span className="text-[11px] text-slate-400">{new Date(n.created_at).toLocaleString()}</span>
              </div>
              <p className="text-xs text-slate-600 mt-1">{n.message}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
