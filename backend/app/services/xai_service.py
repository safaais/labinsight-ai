"""
Explainability service.

Tries SHAP first (TreeExplainer for tree models, LinearExplainer for linear
models); falls back to permutation importance if SHAP is not installed or
fails for some other reason, so the feature is never simply unavailable.
Every result is worded as "influence on the model's prediction," never as
biological cause (see docs/architecture.md, Section 8 / original spec
Section 11).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance

from app.schemas.lab import ExplanationResult, FeatureContribution

try:
    import shap

    _SHAP_AVAILABLE = True
except ImportError:  # pragma: no cover
    _SHAP_AVAILABLE = False


def explain_prediction(
    prediction_id: str,
    model: object,
    features: list[str],
    input_row: dict[str, float],
    background_df: pd.DataFrame,
    target_col: str,
    predicted_value: float,
) -> ExplanationResult:
    """
    Explain a single prediction.

    `target_col` must be the name of the column in `background_df` that the
    model was trained to predict. It is passed explicitly rather than being
    inferred from column order - the previous version guessed by exclusion
    and would have picked an unrelated column (e.g. `patient_id`) whenever
    the dataframe contained metadata columns. See project review notes.
    """
    input_df = pd.DataFrame([{f: input_row[f] for f in features}])

    if _SHAP_AVAILABLE:
        try:
            return _explain_with_shap(
                prediction_id, model, features, input_df, background_df, predicted_value
            )
        except Exception:
            pass  # fall through to permutation importance

    return _explain_with_permutation_importance(
        prediction_id, model, features, input_df, background_df, target_col, predicted_value
    )


def _explain_with_shap(
    prediction_id, model, features, input_df, background_df, predicted_value
) -> ExplanationResult:
    model_type = type(model).__name__
    if "Ridge" in model_type or "Linear" in model_type:
        explainer = shap.LinearExplainer(model, background_df[features])
    else:
        explainer = shap.TreeExplainer(model)

    shap_values = explainer.shap_values(input_df[features])
    values = np.array(shap_values).flatten()

    contributions = sorted(
        (FeatureContribution(feature=f, contribution=round(float(v), 4)) for f, v in zip(features, values)),
        key=lambda c: abs(c.contribution),
        reverse=True,
    )

    return ExplanationResult(
        prediction_id=prediction_id,
        method="shap",
        predicted_value=predicted_value,
        contributions=contributions,
    )


def _explain_with_permutation_importance(
    prediction_id, model, features, input_df, background_df, target_col, predicted_value
) -> ExplanationResult:
    """Fallback: global permutation importance on the background set, used as
    a proxy for per-feature influence when SHAP is unavailable. This is a
    coarser signal than SHAP (global, not specific to this one prediction)
    and is labeled as such via `method`.

    Uses the explicit `target_col` for y_true, not an inferred column.
    """
    if target_col in background_df.columns:
        y = background_df[target_col]
        X = background_df[features]
        # Drop rows where the target is missing so permutation_importance
        # compares against real values, not NaNs.
        mask = y.notna()
        X, y = X[mask], y[mask]
    else:
        # No usable target column - use the model's own predictions as a
        # pseudo-target. This degrades the signal's meaning but keeps the
        # feature-ranking step functional.
        X = background_df[features]
        y = model.predict(X)

    result = permutation_importance(
        model, X, y, n_repeats=10, random_state=42
    )

    contributions = sorted(
        (
            FeatureContribution(feature=f, contribution=round(float(m), 4))
            for f, m in zip(features, result.importances_mean)
        ),
        key=lambda c: abs(c.contribution),
        reverse=True,
    )

    return ExplanationResult(
        prediction_id=prediction_id,
        method="permutation_importance",
        predicted_value=predicted_value,
        contributions=contributions,
    )