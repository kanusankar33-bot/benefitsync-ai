import Link from "next/link";
import { MarketingNav } from "@/components/MarketingNav";
import { MarketingFooter } from "@/components/MarketingFooter";

export default function HowItWorksPage() {
  const steps = [
    { num: "01", title: "Create Your Agency & Employer Groups", desc: "Set up an isolated multi-tenant workspace and add each employer client with renewal dates and benefit plans." },
    { num: "02", title: "Upload Census & Enrollment Files (or Connect SFTP)", desc: "Drag-and-drop CSV or Excel spreadsheets from HRIS, payroll, or carriers—or schedule automated SFTP ingestion." },
    { num: "03", title: "Auto-Map & Save Reusable Templates", desc: "BenefitSync AI detects columns and suggests mappings automatically. Save templates per employer for 1-click future uploads." },
    { num: "04", title: "Run Deterministic Validation & Reconciliation", desc: "Instantly surface terminated employees with active coverage, duplicates, invalid tiers, missing contributions, and cross-file mismatches." },
    { num: "05", title: "Resolve & Export Carrier-Ready Reports", desc: "Review flagged items with BenefitSync Assistant explanations, log resolution notes, and export Excel, CSV, or PDF reports." },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-white">
      <MarketingNav />
      <main className="flex-1 max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <h1 className="text-4xl font-bold text-slate-900 tracking-tight">How BenefitSync AI Works</h1>
        <p className="mt-3 text-lg text-slate-600">Go from messy employer spreadsheets to clean, carrier-ready benefits data in five structured steps.</p>
        <div className="mt-12 space-y-6">
          {steps.map((s) => (
            <div key={s.num} className="flex gap-6 p-6 rounded-2xl border border-slate-200 bg-slate-50/60">
              <div className="text-2xl font-extrabold text-emerald-600 font-mono shrink-0">{s.num}</div>
              <div>
                <h2 className="text-lg font-bold text-slate-900">{s.title}</h2>
                <p className="mt-1 text-sm text-slate-600 leading-relaxed">{s.desc}</p>
              </div>
            </div>
          ))}
        </div>
        <div className="mt-12 flex gap-4">
          <Link href="/register" className="px-6 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm">
            Try It With Sample Data
          </Link>
          <Link href="/contact?type=demo" className="px-6 py-3 rounded-xl border border-slate-300 text-slate-800 font-semibold text-sm">
            Book a Walkthrough
          </Link>
        </div>
      </main>
      <MarketingFooter />
    </div>
  );
}
