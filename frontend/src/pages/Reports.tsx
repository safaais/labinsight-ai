import { useState } from "react";
import { api } from "../services/api";
import type { ReportResponse } from "../services/types";

export default function Reports() {
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function generate() {
    setLoading(true);
    setErr(null);
    try {
      const r = await api.generateReport();
      setReport(r);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to generate report.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-2xl font-semibold text-ink">Reports</h1>
          <p className="mt-1 text-sm text-muted">
            An educational summary of your results, generated from the same deterministic
            calculations used elsewhere in the app.
          </p>
        </div>
        <button
          onClick={generate}
          disabled={loading}
          className="rounded-md bg-brand-500 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600 disabled:opacity-50"
        >
          {loading ? "Generating…" : "Generate report"}
        </button>
      </header>

      {err && (
        <div className="rounded-md border border-status-high/30 bg-status-high/5 px-4 py-3 text-sm text-status-high">
          {err}
        </div>
      )}

      {report && (
        <div className="space-y-4">
          <div className="text-xs text-muted">
            Generated {new Date(report.generated_at).toLocaleString()}
          </div>
          {report.sections.map((s) => (
            <div key={s.title} className="rounded-lg border border-line bg-panel p-5">
              <h2 className="mb-2 font-display text-lg font-semibold text-ink">{s.title}</h2>
              <p className="whitespace-pre-line text-sm leading-relaxed text-ink">{s.content}</p>
            </div>
          ))}
          <div className="rounded-lg border border-status-unknown/30 bg-status-unknown/5 p-4 text-xs text-muted">
            {report.limitations}
          </div>
        </div>
      )}
    </div>
  );
}
