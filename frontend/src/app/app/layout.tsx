"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Building2,
  CreditCard,
  FileBarChart2,
  GitCompare,
  HeartPulse,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Users,
  UsersRound,
  Workflow,
  X,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { AssistantDrawer } from "@/components/AssistantDrawer";
import { useAuth } from "@/lib/auth-context";

const NAV_ITEMS = [
  { href: "/app", label: "Dashboard", icon: LayoutDashboard },
  { href: "/app/employers", label: "Employer Groups", icon: Building2 },
  { href: "/app/employees", label: "Employee Census", icon: Users },
  { href: "/app/benefits", label: "Benefits & Plans", icon: HeartPulse },
  { href: "/app/imports", label: "Import Wizard", icon: UploadCloud },
  { href: "/app/validation", label: "Validation Engine", icon: ShieldAlert },
  { href: "/app/reconciliation", label: "Reconciliation", icon: GitCompare },
  { href: "/app/reports", label: "Reports & Exports", icon: FileBarChart2 },
  { href: "/app/automation", label: "SFTP & Connectors", icon: Workflow },
  { href: "/app/billing", label: "Subscription & Billing", icon: CreditCard },
  { href: "/app/team", label: "Team & Roles", icon: UsersRound },
  { href: "/app/settings", label: "Settings & Audit", icon: Settings },
];

export default function AppWorkspaceLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, organization, loading, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  if (loading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="text-sm font-medium text-slate-500 animate-pulse">Loading BenefitSync AI workspace...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-slate-950 text-slate-300 flex flex-col transform transition-transform lg:translate-x-0 lg:static ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-800/80">
          <Link href="/app">
            <BrandLogo dark />
          </Link>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden text-slate-400">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="px-4 py-3 border-b border-slate-800/80">
          <div className="text-[10px] uppercase tracking-wider text-slate-500 font-semibold">Agency Workspace</div>
          <div className="text-sm font-semibold text-white truncate mt-0.5">{organization?.name || "Platform"}</div>
          <div className="text-[11px] text-emerald-400 capitalize mt-0.5">{user.role.replace(/_/g, " ")}</div>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setSidebarOpen(false)}
                className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  active
                    ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/20"
                    : "text-slate-300 hover:bg-slate-900 hover:text-white"
                }`}
              >
                <item.icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}

          {user.is_super_admin && (
            <div className="pt-4 mt-4 border-t border-slate-800">
              <div className="px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                Platform Control
              </div>
              <Link
                href="/app/admin"
                onClick={() => setSidebarOpen(false)}
                className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  pathname === "/app/admin"
                    ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                    : "text-amber-200/80 hover:bg-slate-900 hover:text-amber-200"
                }`}
              >
                <ShieldCheck className="w-4 h-4 shrink-0" />
                <span>Super Admin</span>
              </Link>
            </div>
          )}
        </nav>

        <div className="p-3 border-t border-slate-800/80">
          <div className="px-3 py-2 text-xs text-slate-400 truncate">
            {user.first_name} {user.last_name}
          </div>
          <button
            onClick={async () => {
              await logout();
              router.push("/login");
            }}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-semibold text-slate-400 hover:text-white hover:bg-slate-900"
          >
            <LogOut className="w-4 h-4" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main content area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button onClick={() => setSidebarOpen(true)} className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100">
              <Menu className="w-5 h-5" />
            </button>
            <h2 className="text-sm font-semibold text-slate-800">
              {NAV_ITEMS.find((n) => n.href === pathname)?.label || (pathname === "/app/admin" ? "Platform Super Admin" : "Workspace")}
            </h2>
          </div>

          <div className="flex items-center gap-3">
            <Link
              href="/app/imports"
              className="hidden sm:inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
            >
              <UploadCloud className="w-3.5 h-3.5" /> New Import
            </Link>
            <button
              onClick={() => setAssistantOpen(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold"
            >
              <Sparkles className="w-3.5 h-3.5 text-emerald-400" /> BenefitSync Assistant
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>

      <AssistantDrawer open={assistantOpen} onClose={() => setAssistantOpen(false)} />
    </div>
  );
}
