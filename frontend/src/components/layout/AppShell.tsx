import React from "react";
import { NavLink } from "react-router-dom";
import { useLabData } from "../../state/LabDataContext";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/results", label: "Lab Results" },
  { to: "/trends", label: "Trends" },
  { to: "/ml-lab", label: "ML Lab" },
  { to: "/assistant", label: "AI Assistant" },
  { to: "/reports", label: "Reports" },
  { to: "/methodology", label: "Methodology" },
];

export default function AppShell({ children }: { children: React.ReactNode }) {
  const { summary } = useLabData();

  return (
    <div className="flex min-h-screen bg-paper">
      <aside className="flex w-60 shrink-0 flex-col border-r border-line bg-panel px-4 py-6">
        <div className="mb-8 px-2">
          <div className="font-display text-lg font-semibold leading-tight text-ink">
            LabInsight <span className="text-brand-500">AI</span>
          </div>
          <div className="mt-0.5 text-[11px] uppercase tracking-wider text-muted">
            Educational · Not diagnostic
          </div>
        </div>

        <nav className="flex flex-1 flex-col gap-0.5">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-brand-50 text-brand-600"
                    : "text-muted hover:bg-paper hover:text-ink"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        {summary?.has_synthetic_data && (
          <div className="mt-4 rounded-md border border-status-unknown/30 bg-status-unknown/5 px-3 py-2 text-[11px] leading-snug text-muted">
            Showing <span className="font-medium text-ink">synthetic demo data</span> — not
            real patient records.
          </div>
        )}
      </aside>

      <main className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-6xl px-8 py-8">{children}</div>
      </main>
    </div>
  );
}
