import Link from "next/link";
import { BrandLogo } from "./BrandLogo";

export function MarketingFooter() {
  return (
    <footer className="bg-slate-950 text-slate-300 border-t border-slate-800">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 grid grid-cols-1 md:grid-cols-4 gap-10">
        <div className="space-y-4">
          <BrandLogo dark />
          <p className="text-sm text-slate-400 leading-relaxed">
            Catch benefits data errors before they become expensive problems.
            Built for independent employee benefits agencies, brokers, and TPAs.
          </p>
        </div>

        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wider text-white mb-4">Product</h4>
          <ul className="space-y-2.5 text-sm">
            <li><Link href="/features" className="hover:text-emerald-400">Features</Link></li>
            <li><Link href="/how-it-works" className="hover:text-emerald-400">How It Works</Link></li>
            <li><Link href="/pricing" className="hover:text-emerald-400">Pricing</Link></li>
            <li><Link href="/security" className="hover:text-emerald-400">Security & Privacy</Link></li>
          </ul>
        </div>

        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wider text-white mb-4">Company</h4>
          <ul className="space-y-2.5 text-sm">
            <li><Link href="/about" className="hover:text-emerald-400">About BenefitSync AI</Link></li>
            <li><Link href="/faq" className="hover:text-emerald-400">FAQ</Link></li>
            <li><Link href="/contact" className="hover:text-emerald-400">Contact & Demo</Link></li>
          </ul>
        </div>

        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wider text-white mb-4">Platform</h4>
          <ul className="space-y-2.5 text-sm">
            <li><Link href="/login" className="hover:text-emerald-400">Agency Sign In</Link></li>
            <li><Link href="/register" className="hover:text-emerald-400">Start 14-Day Free Trial</Link></li>
            <li><Link href="/app" className="hover:text-emerald-400">Launch Workspace</Link></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-slate-800/80 py-6 text-center text-xs text-slate-500">
        © {new Date().getFullYear()} BenefitSync AI. Works alongside Employee Navigator, Ease, Selerix, bswift, and carrier portals.
      </div>
    </footer>
  );
}
