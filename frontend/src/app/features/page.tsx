import Link from "next/link";
import { CheckCircle2, Database, FileSpreadsheet, GitCompare, Shield, Sparkles, Workflow } from "lucide-react";
import { MarketingNav } from "@/components/MarketingNav";
import { MarketingFooter } from "@/components/MarketingFooter";

export default function FeaturesPage() {
  const modules = [
    {
      icon: Database,
      title: "Multi-Employer Group & Employee Census Hub",
      points: [
        "Manage up to 75 employer groups in one isolated agency workspace",
        "Encrypted Tax ID storage with masked display and renewal date tracking",
        "Full employee census + dependent roster with hierarchical matching",
      ],
    },
    {
      icon: FileSpreadsheet,
      title: "9-Step Import Wizard & Reusable Mappings",
      points: [
        "Drag-and-drop CSV and Excel XLSX uploads with automatic column detection",
        "Save reusable column mapping templates per employer or payroll vendor",
        "Sanitized untrusted input parsing with formula-injection protection",
      ],
    },
    {
      icon: Shield,
      title: "Deterministic 15-Category Validation Engine",
      points: [
        "Detects terminated employees with active coverage, duplicate IDs, invalid tiers, and orphan dependents",
        "Severity classification (Critical, High, Medium, Low, Informational)",
        "Custom validation rule builder for Agency Plus organizations",
      ],
    },
    {
      icon: GitCompare,
      title: "Cross-File Matching & Reconciliation",
      points: [
        "Compare Census vs Enrollments, Carrier Eligibility, and Payroll Deductions",
        "4-tier matching priority: Employee ID → External ID → Email → Name+DOB",
        "Uncertain matches never auto-merged—routed to a dedicated Manual Review Queue",
      ],
    },
    {
      icon: Workflow,
      title: "SFTP & Central Data Integration Layer",
      points: [
        "Encrypted SFTP connections (Fernet AES) with live connection testing",
        "Connectors Hub for ADP, Gusto, Workday, Employee Navigator, Ease, bswift, and carriers",
        "Scheduled jobs with retry tracking and full audit logging",
      ],
    },
    {
      icon: Sparkles,
      title: "BenefitSync AI Assistant & 10 Executive Reports",
      points: [
        "Plain-English discrepancy explanations grounded in real organization records",
        "Can be toggled off anytime; never sole authority for coverage decisions",
        "Export CSV, styled Excel (XLSX), and branded PDF reports in one click",
      ],
    },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-white">
      <MarketingNav />
      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="max-w-3xl mb-14">
          <h1 className="text-4xl font-bold text-slate-900 tracking-tight">
            Everything Benefits Agencies Need for Zero-Error Enrollments
          </h1>
          <p className="mt-4 text-lg text-slate-600">
            Designed to operate alongside your existing benefits administration stack—giving brokers and TPAs automated quality control before files reach carriers.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          {modules.map((m) => (
            <div key={m.title} className="p-7 rounded-2xl border border-slate-200 bg-slate-50/50">
              <div className="w-11 h-11 rounded-xl bg-slate-900 text-emerald-400 flex items-center justify-center mb-4">
                <m.icon className="w-5 h-5" />
              </div>
              <h2 className="text-xl font-bold text-slate-900">{m.title}</h2>
              <ul className="mt-4 space-y-2.5">
                {m.points.map((p) => (
                  <li key={p} className="flex items-start gap-2.5 text-sm text-slate-600">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                    <span>{p}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="mt-16 text-center">
          <Link href="/register" className="inline-flex px-6 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm">
            Start Your 14-Day Free Trial
          </Link>
        </div>
      </main>
      <MarketingFooter />
    </div>
  );
}
