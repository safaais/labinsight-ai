export default function Methodology() {
  return (
    <div className="max-w-3xl space-y-8">
      <header>
        <h1 className="font-display text-2xl font-semibold text-ink">Methodology</h1>
        <p className="mt-1 text-sm text-muted">How LabInsight AI works, and what it doesn't do.</p>
      </header>

      <Section title="Not a diagnostic tool">
        LabInsight AI never states or implies a medical diagnosis. It identifies whether a value
        falls below, within, or above the reference range supplied with that result, describes
        statistical patterns (trends, outliers, correlations), and explains what a test generally
        measures. Persistent or concerning results should be discussed with a qualified
        healthcare professional.
      </Section>

      <Section title="Reference ranges are never invented">
        If a reference range isn't provided with a result, LabInsight AI reports the value as
        "no range" rather than guessing or applying a generic default.
      </Section>

      <Section title="Data used in this demo">
        The bundled demo data is entirely{" "}
        <span className="font-medium text-ink">synthetic</span> — generated to have plausible
        Basic Metabolic Panel correlations for demonstration purposes only, and labeled as
        synthetic everywhere it appears. It is not derived from real patient records. See the
        project's <code className="rounded bg-paper px-1 py-0.5">data/README.md</code> for the
        intended migration path to a credentialed MIMIC-IV extract.
      </Section>

      <Section title="How the ML prediction works">
        Given available Basic Metabolic Panel values (Sodium, Potassium, Chloride, CO2, BUN,
        Glucose), three interpretable baseline models (Ridge Regression, Random Forest, Gradient
        Boosting) are trained with a patient-level train/test split — no patient's repeated
        measurements appear in both sets — and compared on MAE, RMSE, and R². The best model by
        MAE is used for the displayed prediction.
      </Section>

      <Section title="Explainability">
        Feature-influence values (via SHAP, with a permutation-importance fallback) describe how
        much each input influenced the <em>model's</em> prediction. They describe model behavior,
        not biological cause and effect.
      </Section>

      <Section title="The AI assistant">
        The assistant answers only using information returned by its tools — your actual data,
        plus a small curated educational reference set — and never performs its own arithmetic.
        Output is checked for diagnosis- or medication-style language before being shown, and
        the assistant works even without an LLM API key via a simplified rule-based fallback.
      </Section>

      <Section title="Limitations">
        This is a portfolio/research project, not a certified medical device. Model performance
        is reported honestly (MAE/RMSE/R² plus residual behavior in the underlying test suite)
        and is never described as "clinical-grade."
      </Section>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section>
      <h2 className="mb-2 font-display text-lg font-semibold text-ink">{title}</h2>
      <p className="text-sm leading-relaxed text-muted">{children}</p>
    </section>
  );
}
