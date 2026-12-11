"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, GitCompare, Play } from "lucide-react";
import { apiRequest } from "@/lib/api";

export default function ReconciliationPage() {
  const [employers, setEmployers] = useState<any[]>([]);
  const [selectedEmployer, setSelectedEmployer] = useState("");
  const [jobs, setJobs] = useState<any[]>([]);
  const [results, setResults] = useState<any[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    const [egs, jbs, res] = await Promise.all([
      apiRequest("/employers"),
      apiRequest("/reconciliation/jobs"),
      apiRequest(`/reconciliation/results${statusFilter ? `?status_filter=${statusFilter}` : ""}`),
    ]);
    setEmployers(egs);
    setJobs(jbs);
    setResults(res);
    if (!selectedEmployer && egs.length > 0) setSelectedEmployer(egs[0].id);
  }

  useEffect(() => {
    load();
  }, [statusFilter]);

  async function handleRun() {
    if (!selectedEmployer) return;
    setLoading(true);
    setError(null);
    try {
      await apiRequest("/reconciliation/run", {
        method: "POST",
        body: JSON.stringify({
          employer_group_id: selectedEmployer,
          name: "Census vs Benefits Enrollment Reconciliation",
        }),
      });
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function resolveDiscrepancy(id: string, status: string) {
    await apiRequest(`/reconciliation/results/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status, resolution_notes: `Marked ${status} by benefits analyst` }),
    });
    await load();
  }

  const latest = jobs[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Employee Matching &amp; Reconciliation</h1>
          <p className="text-sm text-slate-500">Hierarchical matching (Employee ID → External ID → Email → Name+DOB manual review queue).</p>
        </div>

        <div className="flex items-center gap-2">
          <select value={selectedEmployer} onChange={(e) => setSelectedEmployer(e.target.value)} className="px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-medium">
            {employers.map((eg) => <option key={eg.id} value={eg.id}>{eg.name}</option>)}
          </select>
          <button
            disabled={loading}
            onClick={handleRun}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold disabled:opacity-60"
          >
            <Play className="w-3.5 h-3.5" /> {loading ? "Reconciling..." : "Run Reconciliation"}
          </button>
        </div>
      </div>

      {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}

      {latest && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {[
            { label: "Processed", val: latest.total_records_processed },
            { label: "Matched", val: latest.matched_records, cls: "text-emerald-600" },
            { label: "Unmatched", val: latest.unmatched_records, cls: "text-amber-600" },
            { label: "Discrepancies", val: latest.discrepancy_count, cls: "text-orange-600" },
            { label: "Critical Errors", val: latest.critical_errors, cls: "text-red-600" },
            { label: "Manual Review", val: latest.manual_review_count, cls: "text-blue-600" },
          ].map((m) => (
            <div key={m.label} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div className="text-[11px] font-medium text-slate-500">{m.label}</div>
              <div className={`text-xl font-bold mt-1 ${m.cls || "text-slate-900"}`}>{m.val}</div>
            </div>
          ))}
        </div>
      )}

      <div className="flex items-center justify-between">
        <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <GitCompare className="w-4 h-4 text-emerald-600" /> Traceable Discrepancies &amp; Manual Review Queue
        </h2>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs">
          <option value="">All Statuses</option>
          <option value="open">Open</option>
          <option value="manual_review">Manual Review Queue</option>
          <option value="resolved">Resolved</option>
        </select>
      </div>

      <div className="space-y-3">
        {results.map((r) => (
          <div key={r.id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col sm:flex-row sm:items-start justify-between gap-4">
            <div className="space-y-1 text-xs flex-1 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-bold text-slate-900 uppercase">{r.discrepancy_type.replace(/_/g, " ")}</span>
                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${r.severity === "critical" ? "bg-red-100 text-red-700" : "bg-amber-100 text-amber-800"}`}>
                  {r.severity}
                </span>
                <span className="text-slate-500">{r.employer_group_name} · Emp: <strong>{r.employee_code || "N/A"}</strong></span>
                <span className="text-slate-400">Strategy: {r.match_strategy} ({r.match_confidence ?? 0}%)</span>
              </div>
              <p className="text-slate-700">{r.details}</p>
              <p className="text-emerald-700 font-medium">Action: {r.recommended_action}</p>
              <div className="text-[11px] text-slate-400">
                Source A: {r.source_a_file || "—"} ({r.source_a_ref || "—"}) · Source B: {r.source_b_file || "—"} ({r.source_b_ref || "—"})
              </div>
            </div>

            {r.status === "open" || r.status === "manual_review" ? (
              <div className="flex gap-2 shrink-0 sm:pt-0.5">
                <button onClick={() => resolveDiscrepancy(r.id, "resolved")} className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold">Resolve</button>
                <button onClick={() => resolveDiscrepancy(r.id, "ignored")} className="px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-600 text-xs font-semibold">Ignore</button>
              </div>
            ) : (
              <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 shrink-0">
                <CheckCircle2 className="w-4 h-4" /> {r.status}
              </span>
            )}
          </div>
        ))}
        {results.length === 0 && (
          <div className="p-10 text-center text-sm text-slate-400 bg-white rounded-xl border border-slate-200">
            No reconciliation discrepancies found. Click &quot;Run Reconciliation&quot; above to compare Census vs Enrollments.
          </div>
        )}
      </div>
    </div>
  );
}
