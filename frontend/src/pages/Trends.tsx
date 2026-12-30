import { useEffect, useMemo } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useLabData } from "../state/LabDataContext";
import { computeChangeClientSide, computeStatsClientSide } from "../services/api";
import TrendChart from "../components/charts/TrendChart";
import StatusBadge from "../components/StatusBadge";

export default function Trends() {
  const { records, summary, refresh, setSelectedTest } = useLabData();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const selected = searchParams.get("test") ?? summary?.distinct_tests[0] ?? null;

  useEffect(() => {
    refresh();
  }, [refresh]);

  const testRecords = useMemo(
    () => records.filter((r) => r.standardized_test_name === selected).sort((a, b) => a.timestamp.localeCompare(b.timestamp)),
    [records, selected]
  );

  const stats = useMemo(() => computeStatsClientSide(testRecords), [testRecords]);
  const change = useMemo(() => computeChangeClientSide(testRecords), [testRecords]);

  function askAssistant() {
    if (selected) setSelectedTest(selected);
    navigate("/assistant");
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="font-display text-2xl font-semibold text-ink">Trends</h1>
        <p className="mt-1 text-sm text-muted">Historical values for a single test, with its reference range shown as a shaded band.</p>
      </header>

      {!summary || summary.distinct_tests.length === 0 ? (
        <div className="rounded-lg border border-dashed border-line bg-panel px-6 py-10 text-center text-sm text-muted">
          No tests available yet — load data from Lab Results first.
        </div>
      ) : (
        <>
          <div className="flex flex-wrap gap-2">
            {summary.distinct_tests.map((test) => (
              <button
                key={test}
                onClick={() => setSearchParams({ test })}
                className={`rounded-full border px-3 py-1.5 text-sm ${
                  test === selected
                    ? "border-brand-400 bg-brand-50 text-brand-600"
                    : "border-line text-muted hover:border-brand-400 hover:text-ink"
                }`}
              >
                {test}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="rounded-lg border border-line bg-panel p-5 lg:col-span-2">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="font-display text-lg font-semibold text-ink">{selected}</h2>
                <button onClick={askAssistant} className="text-xs font-medium text-brand-500 hover:text-brand-600">
                  Ask about this trend →
                </button>
              </div>
              <TrendChart records={testRecords} />
            </div>

            <div className="space-y-4">
              {stats && (
                <div className="rounded-lg border border-line bg-panel p-5">
                  <h3 className="mb-3 text-xs font-medium uppercase tracking-wide text-muted">Statistics</h3>
                  <dl className="space-y-2 text-sm">
                    <Row label="Latest" value={`${stats.latest_value} `} status={stats.latest_status ?? undefined} />
                    <Row label="Mean" value={String(stats.mean)} />
                    <Row label="Median" value={String(stats.median)} />
                    <Row label="Std. dev." value={String(stats.std)} />
                    <Row label="Range" value={`${stats.min} – ${stats.max}`} />
                    <Row label="Data points" value={String(stats.n)} />
                  </dl>
                </div>
              )}

              {change && (
                <div className="rounded-lg border border-line bg-panel p-5">
                  <h3 className="mb-3 text-xs font-medium uppercase tracking-wide text-muted">Change over time</h3>
                  <p className="text-sm text-ink">
                    {change.direction === "unchanged"
                      ? "No change detected."
                      : `${change.direction[0].toUpperCase()}${change.direction.slice(1)} by ${Math.abs(
                          change.percent_change
                        )}% (${change.first_value} → ${change.last_value}).`}
                  </p>
                  <p className="mt-2 text-xs text-muted">{change.data_sufficiency}</p>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function Row({ label, value, status }: { label: string; value: string; status?: string }) {
  return (
    <div className="flex items-center justify-between">
      <dt className="text-muted">{label}</dt>
      <dd className="flex items-center gap-2 font-medium text-ink">
        {value}
        {status && <StatusBadge status={status as any} />}
      </dd>
    </div>
  );
}
