import Link from "next/link";
import { MarketingNav } from "@/components/MarketingNav";
import { MarketingFooter } from "@/components/MarketingFooter";

export default function AboutPage() {
  return (
    <div className="min-h-screen flex flex-col bg-white">
      <MarketingNav />
      <main className="flex-1 max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-16 space-y-6">
        <h1 className="text-4xl font-bold text-slate-900 tracking-tight">About BenefitSync AI</h1>
        <p className="text-lg text-slate-600 leading-relaxed">
          Independent employee benefits agencies spend hundreds of hours every renewal season reconciling census spreadsheets, payroll deductions, and carrier eligibility files by hand. A single missed termination or invalid coverage tier can cost an employer thousands in unrecoverable premiums.
        </p>
        <p className="text-slate-600 leading-relaxed">
          BenefitSync AI was built to solve that exact problem—without forcing agencies to rip and replace Employee Navigator, Ease, Selerix, or bswift. We provide the central data validation and integration layer connecting SFTP feeds, payroll exports, HRIS platforms, enrollment systems, and insurance carriers.
        </p>
        <div className="pt-4">
          <Link href="/register" className="inline-flex px-6 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm">
            Start Your Free Trial
          </Link>
        </div>
      </main>
      <MarketingFooter />
    </div>
  );
}
