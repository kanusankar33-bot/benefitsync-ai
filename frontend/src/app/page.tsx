import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  FileSpreadsheet,
  GitCompare,
  Lock,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Zap,
} from "lucide-react";
import { MarketingNav } from "@/components/MarketingNav";
import { MarketingFooter } from "@/components/MarketingFooter";

export default function HomePage() {
  return (
    <div className="min-h-screen flex flex-col bg-white">
      <MarketingNav />

      {/* Hero Section */}
      <section className="relative overflow-hidden bg-slate-950 text-white">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,_var(--tw-gradient-stops))] from-emerald-500/20 via-slate-950 to-slate-950 pointer-events-none" />
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 lg:py-28 relative">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/15 border border-emerald-400/30 text-emerald-300 text-xs font-semibold mb-6">
              <Sparkles className="w-3.5 h-3.5" />
              Built for Employee Benefits Agencies, Brokers &amp; TPAs
            </div>
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight leading-[1.08]">
              Stop Fixing Benefits Data Manually.
            </h1>
            <p className="mt-6 text-lg sm:text-xl text-slate-300 leading-relaxed max-w-2xl">
              BenefitSync AI automatically validates employee census and enrollment files, identifies discrepancies, and helps benefits agencies process employer data faster.
            </p>
            <p className="mt-3 text-sm text-emerald-400 font-medium">
              Catch Benefits Data Errors Before They Become Expensive Problems.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Link
                href="/register"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm shadow-lg shadow-emerald-500/20 transition-all"
              >
                Start Free Trial <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href="/contact?type=demo"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 text-white font-semibold text-sm transition-all"
              >
                Book a Demo
              </Link>
              <Link
                href="/login"
                className="inline-flex items-center gap-2 px-4 py-3.5 text-slate-300 hover:text-white font-medium text-sm"
              >
                Explore Live Demo Workspace →
              </Link>
            </div>
            <div className="mt-10 flex flex-wrap gap-6 text-xs text-slate-400">
              <span className="flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-emerald-400" /> Works alongside Employee Navigator, Ease, Selerix &amp; bswift</span>
              <span className="flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-emerald-400" /> Deterministic 15-Rule Validation Engine</span>
              <span className="flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-emerald-400" /> 14-Day Free Trial</span>
            </div>
          </div>
        </div>
      </section>

      {/* Value Pillars */}
      <section className="py-20 bg-slate-50 border-b border-slate-200/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <h2 className="text-3xl font-bold text-slate-900 tracking-tight">
              The Data Integrity Layer for Modern Benefits Agencies
            </h2>
            <p className="mt-3 text-slate-600">
              Never replace your existing ben-admin platform. BenefitSync AI sits right beside your spreadsheets, SFTP feeds, payroll exports, and carrier portals.
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {[
              {
                icon: UploadCloud,
                title: "9-Step Import & Mapping Wizard",
                desc: "Drag-and-drop CSV or Excel files, auto-detect columns, save reusable employer templates, and validate before committing.",
              },
              {
                icon: ShieldCheck,
                title: "Deterministic Validation Engine",
                desc: "Catch terminated employees with active coverage, duplicate IDs, invalid tiers, orphan dependents, and missing employer contributions.",
              },
              {
                icon: GitCompare,
                title: "Cross-File Reconciliation",
                desc: "Hierarchical matching (Employee ID → External ID → Email → Name+DOB manual review queue) with full source-file traceability.",
              },
              {
                icon: Sparkles,
                title: "BenefitSync AI Assistant",
                desc: "Instant plain-English discrepancy explanations and correction guidance—never used as sole authority for coverage decisions.",
              },
              {
                icon: FileSpreadsheet,
                title: "10 Carrier-Ready Reports",
                desc: "Export Executive PDF, styled Excel, and CSV audit packages for every employer group in one click.",
              },
              {
                icon: Lock,
                title: "Multi-Tenant Security First",
                desc: "Strict agency workspace isolation, encrypted SFTP & tax IDs, TOTP MFA, RBAC roles, and PII-safe audit trails.",
              },
            ].map((item) => (
              <div key={item.title} className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm hover:shadow-md transition-shadow">
                <div className="w-11 h-11 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center mb-4">
                  <item.icon className="w-5 h-5" />
                </div>
                <h3 className="text-lg font-semibold text-slate-900">{item.title}</h3>
                <p className="mt-2 text-sm text-slate-600 leading-relaxed">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing Preview */}
      <section className="py-20 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <h2 className="text-3xl font-bold text-slate-900 tracking-tight">Simple, Predictable Agency Pricing</h2>
            <p className="mt-3 text-slate-600">Start with a 14-day free trial. Upgrade or cancel anytime.</p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {[
              {
                name: "Starter",
                price: "$99",
                desc: "For boutique agencies eliminating manual census checks.",
                features: ["5 employer groups", "1,000 employee records", "Deterministic validation engine", "CSV & Excel exports"],
                highlight: false,
              },
              {
                name: "Professional",
                price: "$199",
                desc: "Most popular for independent benefits agencies.",
                features: ["25 employer groups", "5,000 employee records", "Automated reconciliation engine", "SFTP & Data Connectors", "PDF & Historical reports", "Multi-user RBAC"],
                highlight: true,
              },
              {
                name: "Agency Plus",
                price: "$399",
                desc: "For high-volume agencies & TPAs needing custom rules.",
                features: ["75 employer groups", "15,000 employee records", "Custom validation rule builder", "Expanded audit history", "Priority support escalation", "Full Connector Hub"],
                highlight: false,
              },
            ].map((plan) => (
              <div
                key={plan.name}
                className={`rounded-2xl p-7 border flex flex-col justify-between ${
                  plan.highlight
                    ? "bg-slate-950 text-white border-emerald-500 shadow-xl ring-1 ring-emerald-500"
                    : "bg-white text-slate-900 border-slate-200"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-bold">{plan.name}</h3>
                    {plan.highlight && (
                      <span className="px-2.5 py-0.5 text-xs font-semibold rounded-full bg-emerald-500 text-slate-950">
                        Most Popular
                      </span>
                    )}
                  </div>
                  <div className="mt-4 flex items-baseline gap-1">
                    <span className="text-4xl font-extrabold">{plan.price}</span>
                    <span className={plan.highlight ? "text-slate-400 text-sm" : "text-slate-500 text-sm"}>/month</span>
                  </div>
                  <p className={`mt-2 text-sm ${plan.highlight ? "text-slate-300" : "text-slate-600"}`}>{plan.desc}</p>
                  <ul className="mt-6 space-y-2.5 text-sm">
                    {plan.features.map((f) => (
                      <li key={f} className="flex items-center gap-2">
                        <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                        <span>{f}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <Link
                  href="/register"
                  className={`mt-8 block text-center py-2.5 px-4 rounded-xl font-semibold text-sm transition-colors ${
                    plan.highlight
                      ? "bg-emerald-500 hover:bg-emerald-400 text-slate-950"
                      : "bg-slate-900 hover:bg-slate-800 text-white"
                  }`}
                >
                  Start 14-Day Free Trial
                </Link>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Bottom CTA */}
      <section className="bg-slate-950 text-white py-16">
        <div className="max-w-4xl mx-auto px-4 text-center">
          <div className="inline-flex items-center gap-2 text-emerald-400 text-xs font-semibold uppercase tracking-wider mb-3">
            <Zap className="w-4 h-4" /> Go live in 5 minutes
          </div>
          <h2 className="text-3xl font-bold tracking-tight">Ready to Catch Enrollment Errors Before Carriers Do?</h2>
          <p className="mt-3 text-slate-300">
            Create your agency workspace, upload a sample census CSV, and see your first discrepancy report in under two minutes.
          </p>
          <div className="mt-8 flex justify-center gap-4">
            <Link href="/register" className="px-6 py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm">
              Start Free Trial
            </Link>
            <Link href="/contact?type=demo" className="px-6 py-3 rounded-xl border border-slate-700 hover:bg-slate-900 text-white font-semibold text-sm">
              Book a Demo
            </Link>
          </div>
        </div>
      </section>

      <MarketingFooter />
    </div>
  );
}
