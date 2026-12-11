"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Clock,
  FileSpreadsheet,
  HeartPulse,
  ShieldAlert,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "@/lib/api";

const SEVERITY_COLORS: Record<string, string> = {
  Critical: "#DC2626",
  High: "#EA580C",
  Medium: "#D97706",
  Low: "#0284C7",
  Informational: "#64748B",
};

export default function ExecutiveDashboardPage() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest("/dashboard/summary")
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="text-sm text-slate-500">Loading real-time agency analytics...</div>;
  }

  const kpis = data?.kpis || {};
  const charts = data?.charts || {};

  const kpiCards = [
    { label: "Employer Groups", value: kpis.total_employer_groups ?? 0, icon: Building2, color: "text-slate-900" },
    { label: "Employees Tracked", value: kpis.total_employees ?? 0, icon: Users, color: "text-slate-900" },
    { label: "Benefit Enrollments", value: kpis.total_benefit_enrollments ?? 0, icon: HeartPulse, color: "text-slate-900" },
    { label: "Files Processed", value: kpis.files_processed ?? 0, icon: FileSpreadsheet, color: "text-slate-900" },
    { label: "Validation Pass Rate", value: `${kpis.validation_success_rate ?? 100}%`, icon: CheckCircle2, color: "text-emerald-600" },
    { label: "Open Discrepancies", value: kpis.outstanding_discrepancies ?? 0, icon: AlertTriangle, color: "text-amber-600" },
    { label: "Critical Errors", value: kpis.critical_errors ?? 0, icon: ShieldAlert, color: "text-red-600" },
    { label: "Est. Hours Saved", value: `${kpis.estimated_hours_saved ?? 0}h`, icon: Clock, color: "text-emerald-600" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Executive Dashboard</h1>
          <p className="text-sm text-slate-500">Live benefits data integrity metrics backed by your agency database.</p>
        </div>
        <div className="flex gap-2.5">
          <Link href="/app/imports" className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold">
            Upload Census / Enrollment
          </Link>
          <Link href="/app/reconciliation" className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold">
            Run Reconciliation
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {kpiCards.map((c) => (
          <div key={c.label} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
            <div className="flex items-center justify-between text-slate-500">
              <span className="text-xs font-medium">{c.label}</span>
              <c.icon className="w-4 h-4 text-slate-400" />
            </div>
            <div className={`text-2xl font-bold mt-2 ${c.color}`}>{c.value}</div>
          </div>
        ))}
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-4">Discrepancies by Category</h3>
          <div className="h-64">
            {(charts.errors_by_category || []).length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.errors_by_category} layout="vertical" margin={{ left: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" fontSize={11} />
                  <YAxis dataKey="category" type="category" width={140} fontSize={11} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#0F172A" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-slate-400">No discrepancies recorded yet.</div>
            )}
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-4">Open Discrepancies by Severity</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={(charts.discrepancies_by_severity || []).filter((d: any) => d.count > 0)}
                  dataKey="count"
                  nameKey="severity"
                  cx="50%"
                  cy="46%"
                  outerRadius={78}
                  label
                >
                  {(charts.discrepancies_by_severity || [])
                    .filter((d: any) => d.count > 0)
                    .map((entry: any) => (
                      <Cell key={entry.severity} fill={SEVERITY_COLORS[entry.severity] || "#64748B"} />
                    ))}
                </Pie>
                <Tooltip />
                <Legend verticalAlign="bottom" height={28} iconType="circle" />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-4">Errors by Employer Group</h3>
          <div className="h-56">
            {(charts.errors_by_employer || []).length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.errors_by_employer}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="employer" fontSize={11} />
                  <YAxis fontSize={11} />
                  <Tooltip />
                  <Bar dataKey="errors" fill="#10B981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-slate-400">Upload files to see employer error distribution.</div>
            )}
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-4">Recent Audit Activity</h3>
          <div className="space-y-2.5 max-h-56 overflow-y-auto">
            {(data?.recent_activity || []).map((act: any) => (
              <div key={act.id} className="flex items-center justify-between text-xs py-2 border-b border-slate-100 last:border-0">
                <div>
                  <span className="font-semibold text-slate-800">{act.action}</span>
                  <span className="text-slate-400 ml-2">({act.resource_type})</span>
                </div>
                <span className="text-slate-400">{new Date(act.created_at).toLocaleString()}</span>
              </div>
            ))}
            {(data?.recent_activity || []).length === 0 && (
              <div className="text-xs text-slate-400">No recent activity logged yet.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
