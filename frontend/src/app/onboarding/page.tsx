"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { CheckCircle2, Download, UploadCloud, ShieldAlert, ArrowRight } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { apiRequest, downloadFile } from "@/lib/api";

export default function OnboardingPage() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [employerName, setEmployerName] = useState("Summit Precision Manufacturing");
  const [employerCode, setEmployerCode] = useState("SUMMIT-01");
  const [employerId, setEmployerId] = useState<string | null>(null);
  const [importId, setImportId] = useState<string | null>(null);
  const [validationData, setValidationData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function createFirstEmployer(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const eg = await apiRequest("/employers", {
        method: "POST",
        body: JSON.stringify({
          name: employerName,
          employer_code: employerCode,
          expected_employee_count: 25,
          status: "active",
        }),
      });
      setEmployerId(eg.id);
      setStep(2);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleFileUpload(file: File) {
    if (!employerId) return;
    setLoading(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("employer_group_id", employerId);
      fd.append("report_type", "employee_census");
      fd.append("file", file);
      const up = await apiRequest("/imports/upload", { method: "POST", body: fd });
      setImportId(up.id);

      // Auto-apply suggested mapping & run validation immediately for first-use magic
      await apiRequest(`/imports/${up.id}/map`, {
        method: "POST",
        body: JSON.stringify({ column_mapping: up.suggested_mapping, save_template_name: "Default Census Mapping" }),
      });
      const val = await apiRequest(`/imports/${up.id}/validate`, { method: "POST" });
      setValidationData(val);
      setStep(3);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function completeOnboarding() {
    setLoading(true);
    try {
      if (importId) {
        await apiRequest(`/imports/${importId}/approve`, { method: "POST" });
      }
      await apiRequest("/organizations/current", {
        method: "PATCH",
        body: JSON.stringify({ onboarding_completed: true }),
      });
      router.push("/app");
    } catch {
      router.push("/app");
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 py-12 px-4">
      <div className="max-w-3xl mx-auto">
        <div className="flex items-center justify-between mb-8">
          <BrandLogo />
          <button onClick={() => router.push("/app")} className="text-xs font-semibold text-slate-500 hover:text-slate-900">
            Skip to Dashboard →
          </button>
        </div>

        {/* Stepper */}
        <div className="grid grid-cols-3 gap-3 mb-8">
          {[
            { n: 1, label: "1. Add First Employer Group" },
            { n: 2, label: "2. Upload Sample Census" },
            { n: 3, label: "3. Review Discrepancies" },
          ].map((s) => (
            <div
              key={s.n}
              className={`p-3 rounded-xl border text-xs font-semibold flex items-center gap-2 ${
                step >= s.n ? "bg-slate-900 text-white border-slate-900" : "bg-white text-slate-500 border-slate-200"
              }`}
            >
              {step > s.n ? <CheckCircle2 className="w-4 h-4 text-emerald-400" /> : <span className="w-4 h-4 rounded-full bg-emerald-500/20 text-emerald-400 flex items-center justify-center">{s.n}</span>}
              {s.label}
            </div>
          ))}
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-8 shadow-sm">
          {step === 1 && (
            <form onSubmit={createFirstEmployer} className="space-y-5">
              <div>
                <h1 className="text-2xl font-bold text-slate-900">Add your first Employer Group</h1>
                <p className="text-sm text-slate-600 mt-1">Each employer client gets its own census, benefit plans, validation history, and carrier exports.</p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Employer Name</label>
                  <input required value={employerName} onChange={(e) => setEmployerName(e.target.value)} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Employer Group Code</label>
                  <input required value={employerCode} onChange={(e) => setEmployerCode(e.target.value)} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm uppercase" />
                </div>
              </div>
              {error && <p className="text-xs text-red-600">{error}</p>}
              <button disabled={loading} type="submit" className="px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm">
                {loading ? "Saving..." : "Continue to Census Upload"}
              </button>
            </form>
          )}

          {step === 2 && (
            <div className="space-y-6">
              <div>
                <h1 className="text-2xl font-bold text-slate-900">Upload your first Employee Census</h1>
                <p className="text-sm text-slate-600 mt-1">
                  Download our synthetic sample CSV (containing intentional duplicates, missing IDs, and bad emails) or upload your own CSV/XLSX file.
                </p>
              </div>

              <button
                type="button"
                onClick={() => downloadFile("/imports/sample-file/employee_census", "sample_employee_census.csv")}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-emerald-300 bg-emerald-50 text-emerald-800 text-xs font-semibold hover:bg-emerald-100"
              >
                <Download className="w-4 h-4" /> Download Sample Census CSV
              </button>

              <label className="block border-2 border-dashed border-slate-300 hover:border-emerald-500 rounded-2xl p-10 text-center cursor-pointer transition-colors">
                <UploadCloud className="w-10 h-10 text-emerald-600 mx-auto mb-3" />
                <span className="block text-sm font-semibold text-slate-900">
                  {loading ? "Parsing, mapping & validating..." : "Click to upload CSV or Excel (.xlsx)"}
                </span>
                <span className="block text-xs text-slate-500 mt-1">BenefitSync AI will auto-map columns and run all 15 deterministic checks.</span>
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
              {error && <p className="text-xs text-red-600">{error}</p>}
            </div>
          )}

          {step === 3 && validationData && (
            <div className="space-y-6">
              <div className="flex items-start justify-between">
                <div>
                  <h1 className="text-2xl font-bold text-slate-900">Your First Discrepancy Report</h1>
                  <p className="text-sm text-slate-600 mt-1">
                    Processed {validationData.summary.total_rows} rows — found{" "}
                    <strong className="text-red-600">{validationData.summary.error_count} discrepancies</strong>{" "}
                    ({validationData.summary.critical_count} critical).
                  </p>
                </div>
                <span className="px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-bold">
                  {validationData.summary.pass_rate}% Clean
                </span>
              </div>

              <div className="space-y-2.5 max-h-72 overflow-y-auto">
                {validationData.findings.map((f: any) => (
                  <div key={f.id} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50 flex items-start gap-3">
                    <ShieldAlert className={`w-5 h-5 shrink-0 mt-0.5 ${f.severity === "critical" ? "text-red-600" : "text-amber-600"}`} />
                    <div className="text-xs">
                      <div className="font-bold text-slate-900">
                        [{f.rule_code}] {f.rule_name} <span className="uppercase text-[10px] px-1.5 py-0.5 rounded bg-red-100 text-red-700 ml-1">{f.severity}</span>
                      </div>
                      <p className="text-slate-700 mt-0.5">{f.error_message}</p>
                      <p className="text-emerald-700 mt-1 font-medium">Recommended: {f.recommended_correction}</p>
                    </div>
                  </div>
                ))}
              </div>

              <button
                disabled={loading}
                onClick={completeOnboarding}
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-semibold text-sm"
              >
                Approve Clean Records &amp; Enter Workspace <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
