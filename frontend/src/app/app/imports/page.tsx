"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Download, ShieldAlert, UploadCloud } from "lucide-react";
import { apiRequest, downloadFile } from "@/lib/api";

export default function ImportsWizardPage() {
  const [employers, setEmployers] = useState<any[]>([]);
  const [reportTypes, setReportTypes] = useState<any[]>([]);
  const [history, setHistory] = useState<any[]>([]);
  const [savedMappings, setSavedMappings] = useState<any[]>([]);

  // 9-Step Wizard State
  const [step, setStep] = useState(1);
  const [employerId, setEmployerId] = useState("");
  const [reportType, setReportType] = useState("employee_census");
  const [uploadResult, setUploadResult] = useState<any>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [templateName, setTemplateName] = useState("");
  const [validationResult, setValidationResult] = useState<any>(null);
  const [approvalResult, setApprovalResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadMeta() {
    const [egs, rts, hist, maps] = await Promise.all([
      apiRequest("/employers"),
      apiRequest("/imports/report-types"),
      apiRequest("/imports"),
      apiRequest("/imports/mappings"),
    ]);
    setEmployers(egs);
    setReportTypes(rts);
    setHistory(hist);
    setSavedMappings(maps);
    if (!employerId && egs.length > 0) setEmployerId(egs[0].id);
  }

  useEffect(() => {
    loadMeta();
  }, []);

  async function handleFileUpload(file: File) {
    if (!employerId) return;
    setLoading(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("employer_group_id", employerId);
      fd.append("report_type", reportType);
      fd.append("file", file);
      const data = await apiRequest("/imports/upload", { method: "POST", body: fd });
      setUploadResult(data);
      setMapping(data.suggested_mapping || {});
      setStep(5); // Jump to Column Mapping (Steps 3 & 4 completed)
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSaveMappingAndValidate() {
    if (!uploadResult) return;
    setLoading(true);
    setError(null);
    try {
      await apiRequest(`/imports/${uploadResult.id}/map`, {
        method: "POST",
        body: JSON.stringify({
          column_mapping: mapping,
          save_template_name: templateName.trim() || null,
        }),
      });
      const val = await apiRequest(`/imports/${uploadResult.id}/validate`, { method: "POST" });
      setValidationResult(val);
      setStep(8); // Review Discrepancies
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove() {
    if (!uploadResult) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest(`/imports/${uploadResult.id}/approve`, { method: "POST" });
      setApprovalResult(res);
      setStep(9);
      await loadMeta();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function resetWizard() {
    setStep(1);
    setUploadResult(null);
    setValidationResult(null);
    setApprovalResult(null);
    setTemplateName("");
    setError(null);
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">9-Step File Import &amp; Validation Wizard</h1>
          <p className="text-sm text-slate-500">Upload CSV or Excel files, map columns with reusable templates, validate deterministically, and approve.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => downloadFile("/imports/sample-file/employee_census", "sample_employee_census.csv")} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold hover:bg-slate-50">
            <Download className="w-3.5 h-3.5" /> Sample Census CSV
          </button>
          <button onClick={() => downloadFile("/imports/sample-file/benefits_enrollment", "sample_benefits_enrollment.csv")} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold hover:bg-slate-50">
            <Download className="w-3.5 h-3.5" /> Sample Enrollment CSV
          </button>
        </div>
      </div>

      {/* Wizard Container */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-6">
        <div className="flex flex-wrap gap-2 text-xs">
          {[
            { s: 1, label: "1–3. Employer, Type & Upload" },
            { s: 5, label: "4–6. Detect, Map & Preview" },
            { s: 8, label: "7–8. Validate & Review" },
            { s: 9, label: "9. Approved & Committed" },
          ].map((item) => (
            <span
              key={item.s}
              className={`px-3 py-1 rounded-full font-semibold ${
                step >= item.s ? "bg-slate-900 text-emerald-400" : "bg-slate-100 text-slate-500"
              }`}
            >
              {item.label}
            </span>
          ))}
        </div>

        {step < 5 && (
          <div className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Step 1: Select Employer Group</label>
                <select value={employerId} onChange={(e) => setEmployerId(e.target.value)} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm bg-white">
                  {employers.map((eg) => <option key={eg.id} value={eg.id}>{eg.name} ({eg.employer_code})</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Step 2: Select Report Type</label>
                <select value={reportType} onChange={(e) => setReportType(e.target.value)} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm bg-white">
                  {reportTypes.map((rt) => <option key={rt.key} value={rt.key}>{rt.label}</option>)}
                </select>
              </div>
            </div>

            <label className="block border-2 border-dashed border-slate-300 hover:border-emerald-500 rounded-2xl p-10 text-center cursor-pointer transition-colors">
              <UploadCloud className="w-10 h-10 text-emerald-600 mx-auto mb-2" />
              <div className="text-sm font-semibold text-slate-900">
                {loading ? "Uploading & inspecting file..." : "Step 3: Drop or click to upload CSV / Excel (.xlsx)"}
              </div>
              <div className="text-xs text-slate-500 mt-1">All uploads are scanned for magic-byte integrity and formula injection.</div>
              <input
                type="file"
                accept=".csv,.xlsx"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleFileUpload(f);
                }}
              />
            </label>
          </div>
        )}

        {step === 5 && uploadResult && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-bold text-slate-900">Steps 4–6: Column Mapping &amp; Preview</h2>
                <p className="text-xs text-slate-500">Detected {uploadResult.detected_columns.length} columns and {uploadResult.total_rows} rows in <strong>{uploadResult.filename}</strong>.</p>
              </div>
              {savedMappings.length > 0 && (
                <select
                  onChange={(e) => {
                    const tpl = savedMappings.find((m) => m.id === e.target.value);
                    if (tpl) setMapping(tpl.mapping_json);
                  }}
                  className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  <option value="">Load Saved Mapping Template...</option>
                  {savedMappings.map((m) => <option key={m.id} value={m.id}>{m.name} ({m.report_type})</option>)}
                </select>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {uploadResult.detected_columns.map((col: string) => (
                <div key={col} className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                  <div className="text-xs font-semibold text-slate-800 mb-1 truncate">{col}</div>
                  <select
                    value={mapping[col] || ""}
                    onChange={(e) => setMapping({ ...mapping, [col]: e.target.value })}
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  >
                    <option value="">— Ignore Column —</option>
                    {uploadResult.canonical_fields.map((cf: any) => (
                      <option key={cf.key} value={cf.key}>
                        {cf.label}{cf.required ? " *" : ""}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <input
                value={templateName}
                onChange={(e) => setTemplateName(e.target.value)}
                placeholder="Optional: Save mapping template name (e.g., ADP Monthly Census)"
                className="flex-1 min-w-[260px] px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <button
                disabled={loading}
                onClick={handleSaveMappingAndValidate}
                className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
              >
                {loading ? "Running Validation Engine..." : "Run Deterministic Validation →"}
              </button>
            </div>
          </div>
        )}

        {step === 8 && validationResult && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="text-lg font-bold text-slate-900">Steps 7–8: Validation Findings Review</h2>
                <p className="text-xs text-slate-500">
                  {validationResult.summary.total_rows} rows evaluated · {validationResult.summary.valid_rows} clean ·{" "}
                  <strong className="text-red-600">{validationResult.summary.error_count} discrepancies</strong> ({validationResult.summary.critical_count} critical)
                </p>
              </div>
              <div className="flex gap-2">
                <button onClick={resetWizard} className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold">Start Over</button>
                <button disabled={loading} onClick={handleApprove} className="px-5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold">
                  {loading ? "Approving..." : "Step 9: Approve & Commit Import"}
                </button>
              </div>
            </div>

            <div className="space-y-2 max-h-80 overflow-y-auto">
              {validationResult.findings.map((f: any) => (
                <div key={f.id} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50 flex items-start gap-3">
                  <ShieldAlert className={`w-4 h-4 shrink-0 mt-0.5 ${f.severity === "critical" ? "text-red-600" : "text-amber-600"}`} />
                  <div className="text-xs">
                    <div className="font-bold text-slate-900">
                      Row {f.row_number} · [{f.rule_code}] {f.rule_name}
                      <span className="ml-2 uppercase px-1.5 py-0.5 rounded bg-red-100 text-red-700 text-[10px]">{f.severity}</span>
                    </div>
                    <div className="text-slate-700 mt-0.5">{f.error_message}</div>
                    <div className="text-emerald-700 mt-0.5 font-medium">Fix: {f.recommended_correction}</div>
                  </div>
                </div>
              ))}
              {validationResult.findings.length === 0 && (
                <div className="p-6 rounded-xl bg-emerald-50 border border-emerald-200 text-center text-sm text-emerald-800 font-medium">
                  Zero discrepancies detected! All records passed deterministic validation.
                </div>
              )}
            </div>
          </div>
        )}

        {step === 9 && approvalResult && (
          <div className="p-6 rounded-xl bg-emerald-50 border border-emerald-200 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <CheckCircle2 className="w-8 h-8 text-emerald-600" />
              <div>
                <h2 className="font-bold text-emerald-950">Import Approved &amp; Committed</h2>
                <p className="text-xs text-emerald-800 mt-0.5">
                  Inserted: <strong>{approvalResult.inserted}</strong> · Updated: <strong>{approvalResult.updated}</strong> · Skipped: <strong>{approvalResult.skipped}</strong>
                </p>
              </div>
            </div>
            <button onClick={resetWizard} className="px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold">
              Upload Another File
            </button>
          </div>
        )}

        {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}
      </div>

      {/* Import History */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <div className="px-5 py-3.5 border-b border-slate-200 font-bold text-sm text-slate-900">Import History</div>
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">File</th>
              <th className="px-4 py-3">Employer</th>
              <th className="px-4 py-3">Report Type</th>
              <th className="px-4 py-3">Ver</th>
              <th className="px-4 py-3">Rows / Valid</th>
              <th className="px-4 py-3">Errors</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {history.map((h) => (
              <tr key={h.id}>
                <td className="px-4 py-3 font-medium text-slate-900">{h.filename || "—"}</td>
                <td className="px-4 py-3 text-xs text-slate-600">{h.employer_group_name}</td>
                <td className="px-4 py-3 text-xs capitalize">{h.report_type.replace(/_/g, " ")}</td>
                <td className="px-4 py-3 text-xs font-mono">v{h.version}</td>
                <td className="px-4 py-3 text-xs">{h.total_rows} / {h.valid_rows}</td>
                <td className="px-4 py-3 text-xs font-semibold text-red-600">{h.error_count} ({h.critical_count} crit)</td>
                <td className="px-4 py-3">
                  <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-700">{h.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
