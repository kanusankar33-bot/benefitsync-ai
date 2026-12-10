"use client";

import Link from "next/link";
import { useState } from "react";
import { CheckCircle2 } from "lucide-react";
import { MarketingNav } from "@/components/MarketingNav";
import { MarketingFooter } from "@/components/MarketingFooter";

export default function PricingPage() {
  const [annual, setAnnual] = useState(false);

  const plans = [
    {
      name: "Starter",
      monthly: 99,
      annual: 82.5,
      desc: "Essential census & enrollment validation for small agencies.",
      features: ["5 employer groups", "1,000 employee records", "15 deterministic validation rules", "Standard CSV & Excel reports", "Role-based access control"],
    },
    {
      name: "Professional",
      monthly: 199,
      annual: 165.83,
      popular: true,
      desc: "Complete reconciliation & automation for growing agencies.",
      features: ["25 employer groups", "5,000 employee records", "Cross-file reconciliation engine", "Encrypted SFTP & Connectors Hub", "Historical reports & PDF exports", "Unlimited team members"],
    },
    {
      name: "Agency Plus",
      monthly: 399,
      annual: 332.5,
      desc: "Enterprise controls for high-volume agencies & TPAs.",
      features: ["75 employer groups", "15,000 employee records", "Custom validation rule builder", "Expanded audit history & retention", "Priority support & human escalation", "Full BenefitSync AI Assistant"],
    },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-white">
      <MarketingNav />
      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="text-center max-w-2xl mx-auto">
          <h1 className="text-4xl font-bold text-slate-900 tracking-tight">Transparent SaaS Pricing</h1>
          <p className="mt-3 text-slate-600">Every plan starts with a 14-day free trial. Save 2 months with annual billing.</p>
          <div className="mt-6 inline-flex items-center bg-slate-100 p-1 rounded-xl border border-slate-200">
            <button
              onClick={() => setAnnual(false)}
              className={`px-4 py-1.5 rounded-lg text-sm font-semibold transition-colors ${!annual ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"}`}
            >
              Monthly
            </button>
            <button
              onClick={() => setAnnual(true)}
              className={`px-4 py-1.5 rounded-lg text-sm font-semibold transition-colors ${annual ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"}`}
            >
              Annual <span className="text-emerald-600 ml-1">Save 17%</span>
            </button>
          </div>
        </div>

        <div className="mt-12 grid grid-cols-1 md:grid-cols-3 gap-7">
          {plans.map((p) => (
            <div
              key={p.name}
              className={`rounded-2xl p-8 border flex flex-col justify-between ${
                p.popular ? "bg-slate-950 text-white border-emerald-500 shadow-xl" : "bg-white border-slate-200"
              }`}
            >
              <div>
                <div className="flex items-center justify-between">
                  <h2 className="text-xl font-bold">{p.name}</h2>
                  {p.popular && <span className="px-2.5 py-0.5 rounded-full bg-emerald-500 text-slate-950 text-xs font-bold">Popular</span>}
                </div>
                <div className="mt-4 flex items-baseline gap-1">
                  <span className="text-4xl font-extrabold">${annual ? Math.round(p.annual) : p.monthly}</span>
                  <span className={p.popular ? "text-slate-400 text-sm" : "text-slate-500 text-sm"}>/mo</span>
                </div>
                <p className={`mt-2 text-sm ${p.popular ? "text-slate-300" : "text-slate-600"}`}>{p.desc}</p>
                <ul className="mt-6 space-y-3 text-sm">
                  {p.features.map((f) => (
                    <li key={f} className="flex items-center gap-2">
                      <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <Link
                href="/register"
                className={`mt-8 block text-center py-3 rounded-xl font-semibold text-sm ${
                  p.popular ? "bg-emerald-500 hover:bg-emerald-400 text-slate-950" : "bg-slate-900 hover:bg-slate-800 text-white"
                }`}
              >
                Start Free Trial
              </Link>
            </div>
          ))}
        </div>
      </main>
      <MarketingFooter />
    </div>
  );
}
