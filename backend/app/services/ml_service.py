"""
ML service — the deterministic engine behind the "ML Lab" feature.

The LLM never picks the target/features itself. `propose_experiment` does
that with fixed rules over the available dataset, and the LLM only narrates
the proposal before the user confirms and `run_experiment*` trains.

Includes:
- baseline model comparison (Ridge / Random Forest / Gradient Boosting)
- AutoML via Optuna hyperparameter search
- derived classification metrics (Accuracy / Precision / Recall / F1) via
  threshold binarization at the reference upper limit
"""
from __future__ import annotations

import uuid
from typing import Optional

from app.ml.classification import compute_classification_metrics
from app.ml.pipeline import (
    patient_level_split,
    predict_single,
    train_and_evaluate,
    train_with_automl,
)
from app.schemas.lab import (
    ExperimentProposal,
    ExperimentResult,
    ExplanationResult,
    MLTaskType,
    ModelResult,
)
from app.services import xai_service
from app.services.synthetic_data import (
    BMP_FEATURES,
    BMP_REFERENCE_RANGES,
    BMP_TARGET_DEFAULT,
    generate_bmp_dataset,
)

# In-memory stores. A production build would persist these (Postgres).
_EXPERIMENTS: dict[str, dict] = {}
_PREDICTIONS: dict[str, dict] = {}

MIN_ROWS_FOR_TRAINING = 30


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resolve_threshold(target: str) -> Optional[float]:
    """Look up the reference upper limit for the target test, if known."""
    entry = BMP_REFERENCE_RANGES.get(target)
    return entry["high"] if entry else None


# ---------------------------------------------------------------------------
# Proposal
# ---------------------------------------------------------------------------

def propose_experiment(target_test: str = BMP_TARGET_DEFAULT) -> ExperimentProposal:
    if target_test != BMP_TARGET_DEFAULT:
        raise ValueError(
            f"'{target_test}' is not yet a supported prediction target in this "
            f"MVP. Supported target: '{BMP_TARGET_DEFAULT}' (from {BMP_FEATURES})."
        )

    df = generate_bmp_dataset()
    experiment_id = str(uuid.uuid4())
    _EXPERIMENTS[experiment_id] = {
        "dataset": df,
        "target": target_test,
        "features": BMP_FEATURES,
    }

    warning = None
    if len(df) < MIN_ROWS_FOR_TRAINING:
        warning = (
            f"Only {len(df)} rows available; results should be treated as "
            f"indicative only."
        )

    return ExperimentProposal(
        experiment_id=experiment_id,
        target_test=target_test,
        task_type=MLTaskType.REGRESSION,
        candidate_features=BMP_FEATURES,
        n_available_rows=len(df),
        data_sufficiency_warning=warning,
        dataset_is_synthetic=True,
    )


# ---------------------------------------------------------------------------
# Baseline experiment
# ---------------------------------------------------------------------------

def run_experiment(
    experiment_id: str, input_values: Optional[dict[str, float]] = None
) -> ExperimentResult:
    if experiment_id not in _EXPERIMENTS:
        raise KeyError(f"Unknown experiment_id: {experiment_id}")

    exp = _EXPERIMENTS[experiment_id]
    df, target, features = exp["dataset"], exp["target"], exp["features"]

    run = train_and_evaluate(df, target, features)
    exp["run"] = run

    model_results = [
        ModelResult(
            model_name=m.name,
            mae=round(m.mae, 4),
            rmse=round(m.rmse, 4),
            r2=round(m.r2, 4),
        )
        for m in run.trained_models
    ]

    predicted_value = None
    prediction_id = str(uuid.uuid4())

    if input_values:
        predicted_value = predict_single(run.best_model.model, features, input_values)
        _PREDICTIONS[prediction_id] = {
            "experiment_id": experiment_id,
            "input_values": input_values,
            "predicted_value": predicted_value,
        }

    return ExperimentResult(
        experiment_id=experiment_id,
        prediction_id=prediction_id,
        target_test=target,
        features_used=features,
        model_results=model_results,
        best_model=run.best_model.name,
        predicted_value=round(predicted_value, 3) if predicted_value is not None else None,
        input_values=input_values,
        dataset_is_synthetic=True,
    )


# ---------------------------------------------------------------------------
# AutoML experiment
# ---------------------------------------------------------------------------

def run_experiment_with_automl(
    experiment_id: str,
    n_trials_per_model: int = 25,
) -> dict:
    """
    Full AutoML pipeline for a proposed experiment.

    1. Baseline comparison (untuned).
    2. Optuna hyperparameter search per model family (grouped CV).
    3. Refit best config per family on full training set.
    4. Evaluate on held-out patient-level test set with regression metrics
       AND threshold-based classification metrics (Accuracy / Precision /
       Recall / F1) computed at the reference upper limit of the target.
    """
    if experiment_id not in _EXPERIMENTS:
        raise KeyError(f"Unknown experiment_id: {experiment_id}")

    exp = _EXPERIMENTS[experiment_id]
    df, target, features = exp["dataset"], exp["target"], exp["features"]

    automl_run = train_with_automl(
        df, target, features,
        n_trials_per_model=n_trials_per_model,
    )
    exp["automl_run"] = automl_run

    # Baseline table for side-by-side comparison
    baseline_models = [
        {
            "model_name": m.name,
            "mae": round(m.mae, 4),
            "rmse": round(m.rmse, 4),
            "r2": round(m.r2, 4),
        }
        for m in automl_run.baseline.trained_models
    ]

    # Tuned table: best config per family + CV MAE
    tuned_models = [
        {
            "model_name": t.name,
            "best_params": t.best_params,
            "best_cv_mae": round(t.best_cv_mae, 4),
            "n_trials": t.n_trials,
        }
        for t in automl_run.automl.tuned_models
    ]

    # Regression metrics on the held-out test set (best tuned model)
    test_metrics = {
        "mae": round(automl_run.tuned_test_mae, 4),
        "rmse": round(automl_run.tuned_test_rmse, 4),
        "r2": round(automl_run.tuned_test_r2, 4),
    }

    # Classification metrics — only if we know the reference threshold.
    threshold = _resolve_threshold(target)
    classification_metrics = None
    if threshold is not None:
        cm = compute_classification_metrics(
            y_true=automl_run.y_test,
            y_pred=automl_run.y_pred_best,
            threshold=threshold,
        )
        classification_metrics = cm.to_dict()

    return {
        "experiment_id": experiment_id,
        "target_test": target,
        "features_used": features,
        "baseline_models": baseline_models,
        "automl": {
            "search_budget_per_model": automl_run.automl.search_budget_per_model,
            "total_trials": automl_run.automl.total_trials,
            "cv_folds": automl_run.automl.cv_folds,
            "tuned_models": tuned_models,
        },
        "best_model": automl_run.tuned_best_name,
        "test_metrics": test_metrics,
        "classification_metrics": classification_metrics,
        "dataset_is_synthetic": True,
        "disclaimer": (
            "AutoML results are statistical estimates from models trained on "
            "synthetic demonstration data. Classification metrics use the "
            "reference upper limit as a binarization threshold and do not "
            "represent clinical diagnostic performance."
        ),
    }


# ---------------------------------------------------------------------------
# Explanation
# ---------------------------------------------------------------------------

def explain(prediction_id: str) -> ExplanationResult:
    if prediction_id not in _PREDICTIONS:
        raise KeyError(
            f"Unknown prediction_id: {prediction_id}. Run an experiment with "
            "input_values first to get an explainable prediction."
        )

    pred = _PREDICTIONS[prediction_id]
    exp = _EXPERIMENTS[pred["experiment_id"]]
    run = exp["run"]

    return xai_service.explain_prediction(
        prediction_id=prediction_id,
        model=run.best_model.model,
        features=run.features,
        input_row=pred["input_values"],
        background_df=exp["dataset"],
        target_col=exp["target"],
        predicted_value=pred["predicted_value"],
    )


def get_experiment_summary(experiment_id: str) -> dict:
    if experiment_id not in _EXPERIMENTS:
        raise KeyError(f"Unknown experiment_id: {experiment_id}")
    exp = _EXPERIMENTS[experiment_id]
    return {
        "experiment_id": experiment_id,
        "target": exp["target"],
        "features": exp["features"],
        "n_rows": len(exp["dataset"]),
        "has_run": "run" in exp,
        "has_automl": "automl_run" in exp,
    }