"use client";

import { useEffect, useState } from "react";
import { Download, FileBarChart2 } from "lucide-react";
import { apiRequest, downloadFile } from "@/lib/api";

export default function ReportsPage() {
  const [reportTypes, setReportTypes] = useState<any[]>([]);
  const [employers, setEmployers] = useState<any[]>([]);
  const [selectedType, setSelectedType] = useState("reconciliation");
  const [selectedEmployer, setSelectedEmployer] = useState("");
  const [preview, setPreview] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    Promise.all([apiRequest("/reports/types"), apiRequest("/employers")]).then(([rts, egs]) => {
      setReportTypes(rts);
      setEmployers(egs);
    });
  }, []);

  useEffect(() => {
    setLoading(true);
    const q = selectedEmployer ? `?employer_group_id=${selectedEmployer}` : "";
    apiRequest(`/reports/preview/${selectedType}${q}`)
      .then(setPreview)
      .finally(() => setLoading(false));
  }, [selectedType, selectedEmployer]);

  function handleExport(fmt: "csv" | "xlsx" | "pdf") {
    const q = selectedEmployer ? `&employer_group_id=${selectedEmployer}` : "";
    downloadFile(`/reports/export/${selectedType}?format=${fmt}${q}`, `benefitsync_${selectedType}.${fmt}`);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Reports &amp; Exports</h1>
          <p className="text-sm text-slate-500">Generate downloadable CSV, styled Excel (XLSX), and branded PDF audit reports.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => handleExport("csv")} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold hover:bg-slate-50">
            <Download className="w-3.5 h-3.5" /> CSV
          </button>
          <button onClick={() => handleExport("xlsx")} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700">
            <Download className="w-3.5 h-3.5" /> Excel (.xlsx)
          </button>
          <button onClick={() => handleExport("pdf")} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800">
            <Download className="w-3.5 h-3.5" /> PDF Report
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <div className="space-y-2">
          <div className="text-xs font-bold uppercase text-slate-500 mb-2">10 Report Templates</div>
          {reportTypes.map((rt) => (
            <button
              key={rt.key}
              onClick={() => setSelectedType(rt.key)}
              className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 transition-colors ${
                selectedType === rt.key ? "bg-slate-900 text-emerald-400" : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
              }`}
            >
              <FileBarChart2 className="w-4 h-4 shrink-0" />
              <span>{rt.title}</span>
            </button>
          ))}
        </div>

        <div className="lg:col-span-3 space-y-4">
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div>
                <h2 className="font-bold text-slate-900">{preview?.report_title || "Report Preview"}</h2>
                <p className="text-xs text-slate-500">
                  Employer: {preview?.employer_name || "All"} · Records: {preview?.total_records ?? 0} · Errors: {preview?.error_count ?? 0}
                </p>
              </div>
              <select value={selectedEmployer} onChange={(e) => setSelectedEmployer(e.target.value)} className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs bg-white">
                <option value="">All Employer Groups</option>
                {employers.map((eg) => <option key={eg.id} value={eg.id}>{eg.name}</option>)}
              </select>
            </div>

            {loading ? (
              <div className="py-12 text-center text-xs text-slate-400">Building report dataset...</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 border-y border-slate-200 text-slate-500 uppercase">
                    <tr>
                      {(preview?.columns || []).map((c: string) => (
                        <th key={c} className="px-3 py-2.5 whitespace-nowrap">{c}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(preview?.rows || []).slice(0, 25).map((row: any[], idx: number) => (
                      <tr key={idx}>
                        {row.map((cell, cidx) => (
                          <td key={cidx} className="px-3 py-2 text-slate-700 max-w-[240px] truncate">{String(cell ?? "")}</td>
                        ))}
                      </tr>
                    ))}
                    {(preview?.rows || []).length === 0 && (
                      <tr>
                        <td colSpan={10} className="px-3 py-10 text-center text-slate-400">No rows in this report for the selected scope.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
