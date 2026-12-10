import { MarketingNav } from "@/components/MarketingNav";
import { MarketingFooter } from "@/components/MarketingFooter";

const FAQS = [
  {
    q: "Does BenefitSync AI replace Employee Navigator, Ease, Selerix, or bswift?",
    a: "No. BenefitSync AI works alongside your existing benefits administration platform. It validates and reconciles census, enrollment, payroll, and carrier files before errors reach carriers.",
  },
  {
    q: "Does BenefitSync AI use an LLM to decide if an employee record is valid?",
    a: "Never. All 15 validation categories and cross-file reconciliation checks run on a 100% deterministic rule engine. The optional BenefitSync AI Assistant only explains flagged items and recommends next steps—and can be disabled anytime.",
  },
  {
    q: "How are uncertain employee matches handled?",
    a: "Matching prioritizes Employer Employee ID, then External ID, then Work Email. Lower-confidence Name + DOB matches are never auto-merged; they are routed to a dedicated Manual Review Queue.",
  },
  {
    q: "Can one agency access another agency's data?",
    a: "No. Every organization has a strictly isolated multi-tenant workspace enforced on every backend API endpoint and database query.",
  },
  {
    q: "What file formats and export types are supported?",
    a: "You can upload CSV and Excel (XLSX) files or ingest via encrypted SFTP. All 10 operational and audit reports export to CSV, styled Excel (XLSX), and branded PDF.",
  },
];

export default function FaqPage() {
  return (
    <div className="min-h-screen flex flex-col bg-white">
      <MarketingNav />
      <main className="flex-1 max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <h1 className="text-4xl font-bold text-slate-900 tracking-tight">Frequently Asked Questions</h1>
        <div className="mt-10 space-y-5">
          {FAQS.map((f) => (
            <div key={f.q} className="p-6 rounded-2xl border border-slate-200 bg-slate-50/50">
              <h2 className="font-bold text-slate-900">{f.q}</h2>
              <p className="mt-2 text-sm text-slate-600 leading-relaxed">{f.a}</p>
            </div>
          ))}
        </div>
      </main>
      <MarketingFooter />
    </div>
  );
}
