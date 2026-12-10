"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Plus, ShieldAlert } from "lucide-react";
import { apiRequest } from "@/lib/api";

export default function ValidationPage() {
  const [tab, setTab] = useState<"results" | "rules">("results");
  const [results, setResults] = useState<any[]>([]);
  const [rules, setRules] = useState<any[]>([]);
  const [statusFilter, setStatusFilter] = useState("open");
  const [showRuleModal, setShowRuleModal] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ruleForm, setRuleForm] = useState({
    rule_code: "CUST-001",
    name: "",
    description: "",
    severity: "high",
    field: "salary",
    operator: "min_value",
    value: "25000",
    error_message_template: "Field {field} value {value} failed custom rule.",
    recommended_correction: "Verify the value in the employer HRIS.",
  });

  async function load() {
    const [res, rls] = await Promise.all([
      apiRequest(`/validation/results${statusFilter ? `?status_filter=${statusFilter}` : ""}`),
      apiRequest("/validation/rules"),
    ]);
    setResults(res);
    setRules(rls);
  }

  useEffect(() => {
    load();
  }, [statusFilter]);

  async function resolveItem(id: string, newStatus: string) {
    await apiRequest(`/validation/results/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: newStatus, resolution_notes: `Marked ${newStatus} from Validation Engine` }),
    });
    await load();
  }

  async function toggleRule(ruleCode: string, enabled: boolean) {
    await apiRequest(`/validation/rules/${ruleCode}/toggle`, {
      method: "PATCH",
      body: JSON.stringify({ is_enabled: !enabled }),
    });
    await load();
  }

  async function createCustomRule(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/validation/rules", {
        method: "POST",
        body: JSON.stringify({
          rule_code: ruleForm.rule_code,
          name: ruleForm.name,
          description: ruleForm.description,
          category: "custom",
          severity: ruleForm.severity,
          applicable_report_types: ["employee_census", "benefits_enrollment"],
          conditions: { field: ruleForm.field, operator: ruleForm.operator, value: ruleForm.value },
          error_message_template: ruleForm.error_message_template,
          recommended_correction: ruleForm.recommended_correction,
        }),
      });
      setShowRuleModal(false);
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Deterministic Validation Engine</h1>
          <p className="text-sm text-slate-500">Review flagged errors and configure built-in &amp; custom validation rules.</p>
        </div>
        <button onClick={() => setShowRuleModal(true)} className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold">
          <Plus className="w-4 h-4" /> New Custom Rule
        </button>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-2">
        <div className="flex gap-2">
          <button onClick={() => setTab("results")} className={`px-4 py-1.5 rounded-lg text-xs font-semibold ${tab === "results" ? "bg-slate-900 text-white" : "text-slate-600"}`}>
            Flagged Findings ({results.length})
          </button>
          <button onClick={() => setTab("rules")} className={`px-4 py-1.5 rounded-lg text-xs font-semibold ${tab === "rules" ? "bg-slate-900 text-white" : "text-slate-600"}`}>
            Validation Rules ({rules.length})
          </button>
        </div>
        {tab === "results" && (
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs bg-white">
            <option value="open">Open</option>
            <option value="resolved">Resolved</option>
            <option value="ignored">Ignored</option>
            <option value="">All Statuses</option>
          </select>
        )}
      </div>

      {tab === "results" && (
        <div className="space-y-3">
          {results.map((r) => (
            <div key={r.id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-start justify-between gap-4">
              <div className="flex items-start gap-3">
                <ShieldAlert className={`w-5 h-5 shrink-0 mt-0.5 ${r.severity === "critical" ? "text-red-600" : r.severity === "high" ? "text-orange-500" : "text-amber-500"}`} />
                <div className="text-xs space-y-1">
                  <div className="font-bold text-slate-900">
                    [{r.rule_code}] {r.rule_name}
                    <span className="ml-2 uppercase px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 text-[10px]">{r.severity}</span>
                    <span className="ml-2 font-normal text-slate-500">{r.employer_group_name} · Emp: {r.employee_code || "N/A"} · Row {r.row_number || "—"}</span>
                  </div>
                  <p className="text-slate-700">{r.error_message}</p>
                  <p className="text-emerald-700 font-medium">Recommended: {r.recommended_correction}</p>
                </div>
              </div>
              {r.status === "open" ? (
                <div className="flex gap-2">
                  <button onClick={() => resolveItem(r.id, "resolved")} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold">Resolve</button>
                  <button onClick={() => resolveItem(r.id, "ignored")} className="px-3 py-1.5 rounded-lg border border-slate-300 text-slate-600 text-xs font-semibold">Ignore</button>
                </div>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                  <CheckCircle2 className="w-4 h-4" /> {r.status}
                </span>
              )}
            </div>
          ))}
          {results.length === 0 && (
            <div className="p-10 text-center text-sm text-slate-400 bg-white rounded-xl border border-slate-200">
              No validation findings match this filter.
            </div>
          )}
        </div>
      )}

      {tab === "rules" && (
        <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">Rule Name</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3 text-right">Enabled</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rules.map((rule) => (
                <tr key={rule.rule_code}>
                  <td className="px-4 py-3 font-mono text-xs font-bold text-slate-800">{rule.rule_code}</td>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900">{rule.name}</div>
                    <div className="text-xs text-slate-500">{rule.description}</div>
                  </td>
                  <td className="px-4 py-3 uppercase text-xs font-semibold">{rule.severity}</td>
                  <td className="px-4 py-3 text-xs">{rule.is_system_rule ? "System" : "Custom"}</td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => toggleRule(rule.rule_code, rule.is_enabled)}
                      className={`px-3 py-1 rounded-full text-xs font-semibold ${rule.is_enabled ? "bg-emerald-100 text-emerald-700" : "bg-slate-200 text-slate-600"}`}
                    >
                      {rule.is_enabled ? "Enabled" : "Disabled"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showRuleModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl">
            <h2 className="text-lg font-bold text-slate-900">Create Custom Validation Rule</h2>
            <p className="text-xs text-slate-500 mt-0.5">Available on Agency Plus plans.</p>
            <form onSubmit={createCustomRule} className="mt-4 space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <input required placeholder="Rule Code (CUST-001)" value={ruleForm.rule_code} onChange={(e) => setRuleForm({ ...ruleForm, rule_code: e.target.value })} className="px-3 py-2 rounded-lg border text-sm" />
                <select value={ruleForm.severity} onChange={(e) => setRuleForm({ ...ruleForm, severity: e.target.value })} className="px-3 py-2 rounded-lg border text-sm bg-white">
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
              </div>
              <input required placeholder="Rule Name" value={ruleForm.name} onChange={(e) => setRuleForm({ ...ruleForm, name: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm" />
              <input required placeholder="Description" value={ruleForm.description} onChange={(e) => setRuleForm({ ...ruleForm, description: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm" />
              <div className="grid grid-cols-3 gap-2">
                <input required placeholder="Field (e.g. salary)" value={ruleForm.field} onChange={(e) => setRuleForm({ ...ruleForm, field: e.target.value })} className="px-3 py-2 rounded-lg border text-sm" />
                <select value={ruleForm.operator} onChange={(e) => setRuleForm({ ...ruleForm, operator: e.target.value })} className="px-3 py-2 rounded-lg border text-sm bg-white">
                  <option value="required">required</option>
                  <option value="min_value">min_value</option>
                  <option value="max_value">max_value</option>
                  <option value="in_list">in_list</option>
                  <option value="regex">regex</option>
                </select>
                <input placeholder="Expected value" value={ruleForm.value} onChange={(e) => setRuleForm({ ...ruleForm, value: e.target.value })} className="px-3 py-2 rounded-lg border text-sm" />
              </div>
              {error && <div className="p-2.5 rounded-lg bg-red-50 text-xs text-red-700">{error}</div>}
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowRuleModal(false)} className="px-4 py-2 rounded-lg border text-xs font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold">Save Rule</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
