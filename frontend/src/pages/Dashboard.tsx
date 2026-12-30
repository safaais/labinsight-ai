import { useEffect } from "react";
import { useLabData } from "../state/LabDataContext";
import { Link } from "react-router-dom";

const STATUS_ORDER: Array<{ key: "normal" | "high" | "low" | "unknown"; label: string; color: string }> = [
  { key: "normal", label: "Normal", color: "text-status-normal" },
  { key: "high", label: "High", color: "text-status-high" },
  { key: "low", label: "Low", color: "text-status-low" },
  { key: "unknown", label: "No range", color: "text-status-unknown" },
];

export default function Dashboard() {
  const { summary, records, loading, error, refresh } = useLabData();

  useEffect(() => {
    refresh();
  }, [refresh]);

  const hasData = (summary?.total_tests ?? 0) > 0;

  return (
    <div className="space-y-8">
      <header>
        <h1 className="font-display text-2xl font-semibold text-ink">Dashboard</h1>
        <p className="mt-1 text-sm text-muted">
          An overview of your laboratory results relative to their provided reference ranges.
        </p>
      </header>

      {error && (
        <div className="rounded-md border border-status-high/30 bg-status-high/5 px-4 py-3 text-sm text-status-high">
          {error}
        </div>
      )}

      {!loading && !hasData && !error && (
        <div className="rounded-lg border border-dashed border-line bg-panel px-6 py-10 text-center">
          <p className="text-sm text-muted">
            No lab results loaded yet. Upload a lab report to get started.
          </p>
          <div className="mt-4 flex justify-center gap-3">
            <Link
              to="/results"
              className="rounded-md bg-brand-500 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600"
            >
              Upload Lab Report
            </Link>
          </div>
        </div>
      )}

      {hasData && summary && (
        <>
          <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
            <SummaryCard label="Total Tests" value={summary.total_tests} highlight />
            {STATUS_ORDER.map((s) => (
              <SummaryCard
                key={s.key}
                label={s.label}
                value={summary.counts[s.key] ?? 0}
                colorClass={s.color}
              />
            ))}
          </div>

          <section>
            <h2 className="mb-3 font-display text-lg font-semibold text-ink">Tests on file</h2>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4">
              {summary.distinct_tests.map((test) => {
                const testRecords = records.filter(
                  (r) => r.standardized_test_name === test
                );
                const latest = testRecords[testRecords.length - 1];
                return (
                  <Link
                    key={test}
                    to={`/trends?test=${encodeURIComponent(test)}`}
                    className="rounded-lg border border-line bg-panel px-4 py-3 hover:border-brand-400"
                  >
                    <div className="text-sm font-medium text-ink">{test}</div>
                    {latest && (
                      <div className="mt-1 text-xs text-muted">
                        {latest.value} {latest.unit}
                      </div>
                    )}
                  </Link>
                );
              })}
            </div>
          </section>
        </>
      )}
    </div>
  );
}

function SummaryCard({
  label,
  value,
  colorClass,
  highlight,
}: {
  label: string;
  value: number;
  colorClass?: string;
  highlight?: boolean;
}) {
  return (
    <div
      className={`rounded-lg border px-4 py-4 ${
        highlight ? "border-brand-400 bg-brand-50" : "border-line bg-panel"
      }`}
    >
      <div className={`font-display text-2xl font-semibold ${colorClass ?? "text-ink"}`}>{value}</div>
      <div className="mt-0.5 text-xs uppercase tracking-wide text-muted">{label}</div>
    </div>
  );
}