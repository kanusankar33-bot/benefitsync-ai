"use client";

import { useState } from "react";
import { CheckCircle2 } from "lucide-react";
import { MarketingNav } from "@/components/MarketingNav";
import { MarketingFooter } from "@/components/MarketingFooter";
import { apiRequest } from "@/lib/api";

export default function ContactPage() {
  const [leadType, setLeadType] = useState("demo");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [groups, setGroups] = useState("10-25");
  const [message, setMessage] = useState("");
  const [submitted, setSubmitted] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<{ message: string }>("/public/leads", {
        method: "POST",
        body: JSON.stringify({
          lead_type: leadType,
          full_name: fullName,
          email,
          company_name: companyName,
          employer_groups_managed: groups,
          message,
        }),
      });
      setSubmitted(res.message);
    } catch (err: any) {
      setError(err.message || "Unable to submit form");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <MarketingNav />
      <main className="flex-1 max-w-3xl mx-auto w-full px-4 py-16">
        <div className="bg-white rounded-2xl border border-slate-200 p-8 shadow-sm">
          <h1 className="text-3xl font-bold text-slate-900">Contact &amp; Book a Demo</h1>
          <p className="mt-2 text-slate-600 text-sm">
            See how BenefitSync AI automates census validation and carrier reconciliation for your agency.
          </p>

          {submitted ? (
            <div className="mt-8 p-6 rounded-xl bg-emerald-50 border border-emerald-200 flex items-start gap-3">
              <CheckCircle2 className="w-6 h-6 text-emerald-600 shrink-0" />
              <div>
                <h2 className="font-semibold text-emerald-900">Request Received</h2>
                <p className="text-sm text-emerald-800 mt-1">{submitted}</p>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <div className="flex gap-3">
                {[
                  { id: "demo", label: "Book a Demo" },
                  { id: "contact", label: "General Inquiry" },
                ].map((opt) => (
                  <button
                    type="button"
                    key={opt.id}
                    onClick={() => setLeadType(opt.id)}
                    className={`px-4 py-2 rounded-lg text-sm font-semibold border ${
                      leadType === opt.id
                        ? "bg-slate-900 text-white border-slate-900"
                        : "bg-white text-slate-700 border-slate-200"
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name *</label>
                  <input required value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm" placeholder="Jane Smith" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Work Email *</label>
                  <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm" placeholder="jane@agency.com" />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Agency / Company Name</label>
                  <input value={companyName} onChange={(e) => setCompanyName(e.target.value)} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm" placeholder="Midwest Benefits Group" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Employer Groups Managed</label>
                  <select value={groups} onChange={(e) => setGroups(e.target.value)} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm bg-white">
                    <option value="1-5">1–5 Employer Groups</option>
                    <option value="6-25">6–25 Employer Groups</option>
                    <option value="26-75">26–75 Employer Groups</option>
                    <option value="75+">75+ Employer Groups</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">How can we help?</label>
                <textarea rows={4} value={message} onChange={(e) => setMessage(e.target.value)} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm" placeholder="Tell us about your current census and enrollment workflows..." />
              </div>

              {error && <p className="text-sm text-red-600">{error}</p>}

              <button
                disabled={loading}
                type="submit"
                className="w-full py-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm disabled:opacity-60"
              >
                {loading ? "Submitting..." : leadType === "demo" ? "Request Demo" : "Send Message"}
              </button>
            </form>
          )}
        </div>
      </main>
      <MarketingFooter />
    </div>
  );
}
