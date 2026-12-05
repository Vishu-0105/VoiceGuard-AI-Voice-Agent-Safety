import { Download, FileSearch, FlaskConical, Gauge, History, LayoutDashboard, Menu, ScrollText, Settings, ShieldAlert, X } from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { Wordmark } from "../components/Logo";
import { useAsync } from "../hooks/useAsync";
import { api } from "../services/api";

const nav = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/analyze", label: "Conversation Analysis", icon: FileSearch },
  { to: "/history", label: "Conversation History", icon: History },
  { to: "/policies", label: "Policy Management", icon: ScrollText },
  { to: "/violations", label: "Violation Analysis", icon: ShieldAlert },
  { to: "/adversarial", label: "Adversarial Testing", icon: FlaskConical },
  { to: "/benchmarks", label: "Performance Benchmarking", icon: Gauge },
  { to: "/reports", label: "Reports", icon: Download },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function AppLayout() {
  const [open, setOpen] = useState(false);
  const health = useAsync(() => api.health().catch(() => null), []);
  const up = health.data?.status === "ok";
  const sidebar = (
    <div className="flex h-full flex-col border-r border-line bg-white px-4 py-6">
      <div className="px-2 pb-8"><Wordmark /></div>
      <nav className="flex-1 space-y-1" aria-label="Main">
        {nav.map(({ to, label, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end} onClick={() => setOpen(false)}
            className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors ${isActive ? "bg-peach font-semibold text-brand-dark" : "font-medium text-ink-500 hover:bg-canvas hover:text-ink"}`}>
            <Icon size={18} aria-hidden />{label}
          </NavLink>
        ))}
      </nav>
      <div className="mt-4 rounded-xl border border-line bg-canvas px-3.5 py-3 text-xs text-ink-400">
        <div className="flex items-center gap-2 font-semibold text-ink">
          <span className={`inline-block h-2 w-2 rounded-full ${health.loading ? "bg-ink-300" : up ? "bg-sev-ok" : "bg-sev-critical"}`} aria-hidden />
          {health.loading ? "Checking status…" : up ? "Backend healthy" : "Backend unavailable"}
        </div>
        <div className="mt-1">Offline engine · no API key required</div>
      </div>
    </div>
  );
  return (
    <div className="min-h-screen lg:flex">
      <aside className="hidden w-[292px] shrink-0 lg:block"><div className="fixed inset-y-0 w-[292px]">{sidebar}</div></aside>
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-line bg-white px-4 py-3 lg:hidden">
        <Wordmark />
        <button className="rounded-lg p-2 text-ink hover:bg-canvas" aria-label={open ? "Close menu" : "Open menu"} onClick={() => setOpen(!open)}>{open ? <X /> : <Menu />}</button>
      </header>
      {open && <div className="fixed inset-x-0 bottom-0 top-[65px] z-20 overflow-y-auto lg:hidden">{sidebar}</div>}
      <main className="min-w-0 flex-1 px-4 py-6 sm:px-8 sm:py-8"><div className="mx-auto max-w-[1280px]"><Outlet /></div></main>
    </div>
  );
}
