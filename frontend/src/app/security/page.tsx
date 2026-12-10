import { ShieldCheck, Lock, FileCheck, EyeOff, KeyRound, Server } from "lucide-react";
import { MarketingNav } from "@/components/MarketingNav";
import { MarketingFooter } from "@/components/MarketingFooter";

export default function SecurityPage() {
  const pillars = [
    { icon: Lock, title: "Strict Tenant Isolation", desc: "Every database table and API query enforces organization ownership. Agencies can never view or access another agency's records." },
    { icon: KeyRound, title: "Encryption at Rest & in Transit", desc: "TLS encryption in transit, bcrypt password hashing, and Fernet symmetric encryption for SFTP credentials, Tax IDs, and MFA secrets." },
    { icon: ShieldCheck, title: "Untrusted File Upload Hardening", desc: "Extension allowlists, file size caps, binary magic-byte inspection, and CSV/Excel formula-injection neutralization." },
    { icon: EyeOff, title: "PII-Safe Audit Logging & AI Minimization", desc: "Audit trails redact sensitive fields by design. Optional AI assistance transmits minimum-necessary context and can be disabled per organization." },
    { icon: FileCheck, title: "Role-Based Access Control & TOTP MFA", desc: "Six granular roles from Read-Only to Agency Owner, plus built-in authenticator-app multi-factor authentication." },
    { icon: Server, title: "HIPAA & BAA Readiness Architecture", desc: "Security controls designed to support regulated benefits workflows. Business Associate Agreements (BAAs) are assessed and executed before processing PHI." },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-white">
      <MarketingNav />
      <main className="flex-1 max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="max-w-3xl">
          <h1 className="text-4xl font-bold text-slate-900 tracking-tight">Security &amp; Privacy Built Into Every Layer</h1>
          <p className="mt-4 text-lg text-slate-600">
            Benefits agencies trust BenefitSync AI with sensitive workforce and enrollment data. Security is foundational to our architecture—never an afterthought.
          </p>
        </div>
        <div className="mt-12 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {pillars.map((p) => (
            <div key={p.title} className="p-6 rounded-2xl border border-slate-200 bg-white shadow-sm">
              <div className="w-10 h-10 rounded-xl bg-slate-900 text-emerald-400 flex items-center justify-center mb-4">
                <p.icon className="w-5 h-5" />
              </div>
              <h2 className="font-bold text-slate-900">{p.title}</h2>
              <p className="mt-2 text-sm text-slate-600 leading-relaxed">{p.desc}</p>
            </div>
          ))}
        </div>
      </main>
      <MarketingFooter />
    </div>
  );
}
