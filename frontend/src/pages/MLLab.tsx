import { useState } from "react";
import { api } from "../services/api";
import type { ExperimentProposal, ExperimentResult, ExplanationResult } from "../services/types";
import FeatureImportanceChart from "../components/charts/FeatureImportanceChart";

const DEFAULT_INPUTS: Record<string, number> = {
  Sodium: 139,
  Potassium: 4.2,
  Chloride: 103,
  CO2: 26,
  BUN: 14,
  Glucose: 95,
};

export default function MLLab() {
  const [proposal, setProposal] = useState<ExperimentProposal | null>(null);
  const [result, setResult] = useState<ExperimentResult | null>(null);
  const [explanation, setExplanation] = useState<ExplanationResult | null>(null);
  const [inputs, setInputs] = useState<Record<string, number>>(DEFAULT_INPUTS);
  const [busy, setBusy] = useState<"propose" | "run" | "explain" | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function handlePropose() {
    setBusy("propose");
    setErr(null);
    setResult(null);
    setExplanation(null);
    try {
      const p = await api.proposeExperiment("Creatinine");
      setProposal(p);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to propose experiment.");
    } finally {
      setBusy(null);
    }
  }

  async function handleRun() {
    if (!proposal) return;
    setBusy("run");
    setErr(null);
    setExplanation(null);
    try {
      const r = await api.runExperiment(proposal.experiment_id, inputs);
      setResult(r);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to run experiment.");
    } finally {
      setBusy(null);
    }
  }

  async function handleExplain() {
    if (!result) return;
    setBusy("explain");
    setErr(null);
    try {
      const ex = await api.explainPrediction(result.prediction_id);
      setExplanation(ex);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to explain prediction.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="font-display text-2xl font-semibold text-ink">ML Lab</h1>
        <p className="mt-1 text-sm text-muted">
          Propose, train, compare, and explain a model that predicts a missing lab value from
          related measurements. Trained on clearly labeled synthetic demonstration data — see{" "}
          <a href="/methodology" className="text-brand-500 underline">
            Methodology
          </a>{" "}
          for the real-data migration path.
        </p>
      </header>

      {err && (
        <div className="rounded-md border border-status-high/30 bg-status-high/5 px-4 py-3 text-sm text-status-high">
          {err}
        </div>
      )}

      {/* Step 1: propose */}
      <section className="rounded-lg border border-line bg-panel p-5">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-semibold text-ink">1. Propose an experiment</h2>
          <button
            onClick={handlePropose}
            disabled={busy === "propose"}
            className="rounded-md bg-brand-500 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600 disabled:opacity-50"
          >
            {busy === "propose" ? "Profiling data…" : "Propose: predict Creatinine"}
          </button>
        </div>

        {proposal && (
          <div className="mt-4 grid grid-cols-2 gap-4 text-sm md:grid-cols-4">
            <Info label="Target" value={proposal.target_test} />
            <Info label="Task type" value={proposal.task_type} />
            <Info label="Rows available" value={String(proposal.n_available_rows)} />
            <Info label="Predictors" value={proposal.candidate_features.join(", ")} span />
            {proposal.data_sufficiency_warning && (
              <div className="col-span-full rounded-md bg-status-unknown/10 px-3 py-2 text-xs text-muted">
                {proposal.data_sufficiency_warning}
              </div>
            )}
          </div>
        )}
      </section>

      {/* Step 2: run */}
      {proposal && (
        <section className="rounded-lg border border-line bg-panel p-5">
          <h2 className="mb-4 font-display text-lg font-semibold text-ink">2. Set input values &amp; run</h2>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-6">
            {proposal.candidate_features.map((f) => (
              <label key={f} className="text-xs text-muted">
                {f}
                <input
                  type="number"
                  step="0.1"
                  value={inputs[f] ?? ""}
                  onChange={(e) => setInputs((prev) => ({ ...prev, [f]: parseFloat(e.target.value) }))}
                  className="mt-1 block w-full rounded-md border border-line px-2 py-1.5 text-sm text-ink outline-none focus:border-brand-400"
                />
              </label>
            ))}
          </div>
          <button
            onClick={handleRun}
            disabled={busy === "run"}
            className="mt-4 rounded-md bg-brand-500 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600 disabled:opacity-50"
          >
            {busy === "run" ? "Training models…" : "Train & compare models"}
          </button>
        </section>
      )}

      {/* Step 3: results */}
      {result && (
        <section className="rounded-lg border border-line bg-panel p-5">
          <h2 className="mb-4 font-display text-lg font-semibold text-ink">3. Model comparison</h2>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
                <th className="py-2">Model</th>
                <th className="py-2">MAE</th>
                <th className="py-2">RMSE</th>
                <th className="py-2">R²</th>
              </tr>
            </thead>
            <tbody>
              {result.model_results.map((m) => (
                <tr key={m.model_name} className={`border-b border-line last:border-0 ${m.model_name === result.best_model ? "bg-brand-50" : ""}`}>
                  <td className="py-2 font-medium text-ink">
                    {m.model_name} {m.model_name === result.best_model && <span className="text-xs text-brand-500">(best)</span>}
                  </td>
                  <td className="py-2 text-ink">{m.mae.toFixed(3)}</td>
                  <td className="py-2 text-ink">{m.rmse.toFixed(3)}</td>
                  <td className="py-2 text-ink">{m.r2.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {result.predicted_value !== null && (
            <div className="mt-4 rounded-md border border-brand-400 bg-brand-50 px-4 py-3">
              <div className="text-xs uppercase tracking-wide text-brand-600">Predicted {result.target_test}</div>
              <div className="font-display text-2xl font-semibold text-ink">{result.predicted_value}</div>
            </div>
          )}

          <p className="mt-3 text-xs text-muted">{result.disclaimer}</p>

          <button
            onClick={handleExplain}
            disabled={busy === "explain"}
            className="mt-4 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink hover:border-brand-400 disabled:opacity-50"
          >
            {busy === "explain" ? "Computing explanation…" : "Explain this prediction"}
          </button>
        </section>
      )}

      {/* Step 4: explanation */}
      {explanation && (
        <section className="rounded-lg border border-line bg-panel p-5">
          <h2 className="mb-1 font-display text-lg font-semibold text-ink">4. Feature influence</h2>
          <p className="mb-4 text-xs uppercase tracking-wide text-muted">
            Method: {explanation.method === "shap" ? "SHAP" : "Permutation importance (fallback)"}
          </p>
          <FeatureImportanceChart contributions={explanation.contributions} />
          <p className="mt-4 text-xs text-muted">{explanation.note}</p>
        </section>
      )}
    </div>
  );
}

function Info({ label, value, span }: { label: string; value: string; span?: boolean }) {
  return (
    <div className={span ? "col-span-full" : ""}>
      <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
      <div className="font-medium text-ink">{value}</div>
    </div>
  );
}
