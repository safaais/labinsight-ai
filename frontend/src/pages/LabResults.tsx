import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useLabData } from "../state/LabDataContext";
import StatusBadge from "../components/StatusBadge";

/**
 * Format an ISO timestamp as YYYY-MM-DD.
 *
 * The previous version used `toLocaleDateString()` which produced
 * inconsistent output across locales (e.g. "32025/10/" in some cases).
 * This explicit formatter is stable and readable.
 */
function formatDate(iso: string): string {
  try {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const dd = String(d.getDate()).padStart(2, "0");
    return `${yyyy}-${mm}-${dd}`;
  } catch {
    return iso;
  }
}

export default function LabResults() {
  const {
    records,
    loading,
    error,
    refresh,
    uploadFile,
    uploadFromUrl,
    clearAll,
    setSelectedTest,
  } = useLabData();

  const [uploadMsg, setUploadMsg] = useState<string | null>(null);
  const [showUrlField, setShowUrlField] = useState(false);
  const [urlValue, setUrlValue] = useState("");
  const [patientId, setPatientId] = useState("ME");
  const [reportDate, setReportDate] = useState("");
  const [busy, setBusy] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;

    setBusy(true);
    setUploadMsg(null);
    try {
      const result = await uploadFile(
        file,
        patientId || "ME",
        reportDate || undefined
      );
      setUploadMsg(
        `${result.accepted} row(s) accepted, ${result.rejected} rejected.` +
          (result.warnings.length ? ` ${result.warnings.join(" ")}` : "")
      );
    } catch (err) {
      setUploadMsg(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleUrlFetch() {
    const url = urlValue.trim();
    if (!url) return;

    setBusy(true);
    setUploadMsg(null);
    try {
      const result = await uploadFromUrl(url, patientId || "ME");
      setUploadMsg(
        `${result.accepted} row(s) accepted from URL, ${result.rejected} rejected.` +
          (result.warnings.length ? ` ${result.warnings.join(" ")}` : "")
      );
      setUrlValue("");
      setShowUrlField(false);
    } catch (err) {
      setUploadMsg(err instanceof Error ? err.message : "Failed to fetch URL.");
    } finally {
      setBusy(false);
    }
  }

  function askAbout(testName: string) {
    setSelectedTest(testName);
    navigate("/assistant");
  }

  return (
    <div className="space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-semibold text-ink">Lab Results</h1>
          <p className="mt-1 text-sm text-muted">
            Every recorded measurement, standardized to canonical test names and classified
            against the reference range provided with each result.
          </p>
        </div>
        <div className="flex shrink-0 gap-2">
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.xlsx,.xls,.pdf,application/pdf"
            onChange={handleFileChange}
            className="hidden"
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={busy}
            className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink hover:border-brand-400 disabled:opacity-50"
          >
            {busy ? "Uploading…" : "Upload Lab Report"}
          </button>
          <button
            onClick={() => setShowUrlField((v) => !v)}
            className="rounded-md border border-line px-3 py-2 text-sm font-medium text-ink hover:border-brand-400"
          >
            {showUrlField ? "Cancel" : "From URL"}
          </button>
          {records.length > 0 && (
            <button
              onClick={clearAll}
              className="rounded-md border border-status-high/30 px-3 py-2 text-sm font-medium text-status-high hover:bg-status-high/5"
            >
              Clear all
            </button>
          )}
        </div>
      </header>

      {/* URL ingestion panel */}
      {showUrlField && (
        <div className="rounded-md border border-line bg-panel p-4">
          <div className="mb-3">
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-muted">
              Report URL
            </label>
            <input
              type="url"
              placeholder="https://lab.example.com/report.pdf"
              value={urlValue}
              onChange={(e) => setUrlValue(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleUrlFetch()}
              className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm text-ink focus:border-brand-400 focus:outline-none"
            />
            <p className="mt-1 text-xs text-muted">
              Direct link to a .csv, .xlsx, or .pdf file, or a page containing a lab table.
            </p>
          </div>
          <button
            onClick={handleUrlFetch}
            disabled={busy || !urlValue.trim()}
            className="rounded-md bg-brand-500 px-3 py-2 text-sm font-medium text-white hover:bg-brand-600 disabled:opacity-50"
          >
            {busy ? "Fetching…" : "Fetch"}
          </button>
        </div>
      )}

      {/* Patient / report metadata (optional) */}
      <div className="flex gap-4 text-xs">
        <label className="flex items-center gap-2">
          <span className="font-medium uppercase tracking-wide text-muted">Patient ID</span>
          <input
            type="text"
            value={patientId}
            onChange={(e) => setPatientId(e.target.value)}
            className="w-24 rounded-md border border-line bg-paper px-2 py-1 text-ink focus:border-brand-400 focus:outline-none"
          />
        </label>
        <label className="flex items-center gap-2">
          <span className="font-medium uppercase tracking-wide text-muted">Report date</span>
          <input
            type="date"
            value={reportDate}
            onChange={(e) => setReportDate(e.target.value)}
            className="rounded-md border border-line bg-paper px-2 py-1 text-ink focus:border-brand-400 focus:outline-none"
          />
        </label>
        <span className="self-center text-muted">
          (used when the file itself doesn't contain this information)
        </span>
      </div>

      {uploadMsg && (
        <div className="rounded-md border border-line bg-panel px-4 py-2 text-sm text-ink">
          {uploadMsg}
        </div>
      )}
      {error && (
        <div className="rounded-md border border-status-high/30 bg-status-high/5 px-4 py-3 text-sm text-status-high">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-lg border border-line bg-panel">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-line bg-paper text-left text-xs uppercase tracking-wide text-muted">
              <th className="px-4 py-3 font-medium">Test</th>
              <th className="px-4 py-3 font-medium">Value</th>
              <th className="px-4 py-3 font-medium">Reference Range</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium">Date</th>
              <th className="px-4 py-3 font-medium"></th>
            </tr>
          </thead>
          <tbody>
            {records.length === 0 && !loading && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-sm text-muted">
                  No results yet. Upload a lab report (CSV, Excel, or PDF) to get started.
                </td>
              </tr>
            )}
            {[...records]
              .sort((a, b) => b.timestamp.localeCompare(a.timestamp))
              .map((r) => (
                <tr key={r.id} className="border-b border-line last:border-0 hover:bg-paper/60">
                  <td className="px-4 py-3 font-medium text-ink">
                    {r.standardized_test_name}
                  </td>
                  <td className="px-4 py-3 text-ink">
                    {r.value} <span className="text-muted">{r.unit}</span>
                  </td>
                  <td className="px-4 py-3 text-muted">
                    {r.reference_low !== null && r.reference_high !== null
                      ? `${r.reference_low}–${r.reference_high}`
                      : "not provided"}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={r.status} />
                  </td>
                  <td className="px-4 py-3 text-muted">{formatDate(r.timestamp)}</td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => askAbout(r.standardized_test_name)}
                      className="text-xs font-medium text-brand-500 hover:text-brand-600"
                    >
                      Ask about this →
                    </button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}