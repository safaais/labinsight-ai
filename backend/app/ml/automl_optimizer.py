"""
Optuna-based hyperparameter optimization for the LabInsight ML pipeline.

This module adds true AutoML capabilities on top of the baseline model
comparison in `pipeline.py`:

- Each baseline model family (Ridge, Random Forest, Gradient Boosting) is
  tuned using Bayesian optimization (TPE sampler) over a defined search
  space.
- The best configuration per model family is selected by grouped
  cross-validated MAE on the training set only - the test set is never
  touched during search.
- GroupKFold is used so that a patient's repeated measurements never
  appear in both CV-train and CV-validation folds, mirroring the
  patient-level split used for the outer train/test partition.

Search budgets are deliberately small by default (n_trials_per_model) so
the pipeline runs in a few minutes on a laptop without a GPU.

This module operates on already-split training data. It does not perform
the train/test split itself; that responsibility stays in pipeline.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
import optuna
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import GroupKFold


# Silence Optuna's per-trial logging by default; the service layer
# reports the final summary.
optuna.logging.set_verbosity(optuna.logging.WARNING)


# ---------------------------------------------------------------------------
# Result containers
# ---------------------------------------------------------------------------

@dataclass
class TunedModel:
    """A single tuned model family result."""
    name: str
    best_params: dict[str, Any]
    best_cv_mae: float
    n_trials: int
    trial_history: list[float] = field(default_factory=list)


@dataclass
class AutoMLResult:
    """Aggregate result of the AutoML search across all model families."""
    tuned_models: list[TunedModel]
    total_trials: int
    search_budget_per_model: int
    cv_folds: int


# ---------------------------------------------------------------------------
# Search spaces
#
# Each function defines the hyperparameter search space for one model
# family. The spaces are intentionally bounded to keep tuning fast and
# to avoid configurations that overfit small tabular datasets.
# ---------------------------------------------------------------------------

def _ridge_space(trial: optuna.Trial) -> dict[str, Any]:
    return {
        # Log-uniform over 6 orders of magnitude - standard for L2
        # regularization strength.
        "alpha": trial.suggest_float("alpha", 1e-4, 1e2, log=True),
    }


def _rf_space(trial: optuna.Trial) -> dict[str, Any]:
    return {
        "n_estimators": trial.suggest_int("n_estimators", 50, 400, step=50),
        "max_depth": trial.suggest_int("max_depth", 2, 12),
        "min_samples_split": trial.suggest_int("min_samples_split", 2, 20),
        "min_samples_leaf": trial.suggest_int("min_samples_leaf", 1, 10),
        "max_features": trial.suggest_categorical(
            "max_features", ["sqrt", "log2", None]
        ),
    }


def _gb_space(trial: optuna.Trial) -> dict[str, Any]:
    return {
        "n_estimators": trial.suggest_int("n_estimators", 50, 400, step=50),
        "max_depth": trial.suggest_int("max_depth", 2, 8),
        "learning_rate": trial.suggest_float(
            "learning_rate", 0.01, 0.3, log=True
        ),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0),
        "min_samples_leaf": trial.suggest_int("min_samples_leaf", 1, 10),
    }


# (name, search-space builder, model constructor)
#
# The model constructor takes **params and returns a fresh, unfitted
# estimator. random_state is fixed for reproducibility. n_jobs=-1 on
# RandomForest enables parallelism within each fit, which speeds up the
# inner CV loop considerably on multi-core machines.
_MODEL_SPECS: list[tuple[str, Callable[[optuna.Trial], dict], Callable[..., Any]]] = [
    (
        "Ridge Regression",
        _ridge_space,
        lambda **p: Ridge(random_state=42, **p),
    ),
    (
        "Random Forest",
        _rf_space,
        lambda **p: RandomForestRegressor(
            random_state=42, n_jobs=-1, **p
        ),
    ),
    (
        "Gradient Boosting",
        _gb_space,
        lambda **p: GradientBoostingRegressor(random_state=42, **p),
    ),
]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def tune_all_models(
    X_train: np.ndarray,
    y_train: np.ndarray,
    groups_train: np.ndarray,
    n_trials_per_model: int = 25,
    cv_folds: int = 3,
    seed: int = 42,
) -> AutoMLResult:
    """
    Run Optuna hyperparameter search for each baseline model family.

    Parameters
    ----------
    X_train : np.ndarray
        Training features, shape (n_samples, n_features).
    y_train : np.ndarray
        Training target, shape (n_samples,).
    groups_train : np.ndarray
        Patient IDs aligned with X_train / y_train. Used for GroupKFold
        so that a patient's repeated measurements are not split across
        CV folds.
    n_trials_per_model : int, default 25
        Optuna trials per model family. Higher values improve tuning
        quality at the cost of runtime. 25 trials per family typically
        completes in 30-90 seconds per model on a laptop for small
        tabular datasets.
    cv_folds : int, default 3
        Number of GroupKFold splits. Will be reduced automatically if
        there are fewer unique patients than requested folds.
    seed : int, default 42
        Sampler seed for reproducibility.

    Returns
    -------
    AutoMLResult
        Contains the best configuration found for each model family,
        the CV MAE achieved by each, and per-trial history.
    """
    # GroupKFold requires n_splits <= number of unique groups.
    n_groups = len(set(groups_train.tolist()))
    effective_folds = min(cv_folds, n_groups)
    if effective_folds < 2:
        raise ValueError(
            f"AutoML requires at least 2 distinct patients to cross-validate; "
            f"got {n_groups}."
        )

    tuned: list[TunedModel] = []
    total_trials = 0

    for name, space_fn, ctor in _MODEL_SPECS:
        sampler = optuna.samplers.TPESampler(seed=seed)
        study = optuna.create_study(direction="minimize", sampler=sampler)

        history: list[float] = []

        def objective(trial: optuna.Trial) -> float:
            params = space_fn(trial)
            model = ctor(**params)

            gkf = GroupKFold(n_splits=effective_folds)
            fold_maes: list[float] = []
            for train_idx, val_idx in gkf.split(
                X_train, y_train, groups=groups_train
            ):
                model.fit(X_train[train_idx], y_train[train_idx])
                preds = model.predict(X_train[val_idx])
                fold_maes.append(
                    float(mean_absolute_error(y_train[val_idx], preds))
                )

            mae = float(np.mean(fold_maes))
            history.append(mae)
            return mae

        study.optimize(
            objective,
            n_trials=n_trials_per_model,
            show_progress_bar=False,
        )
        total_trials += len(study.trials)

        tuned.append(
            TunedModel(
                name=name,
                best_params=dict(study.best_params),
                best_cv_mae=float(study.best_value),
                n_trials=len(study.trials),
                trial_history=history,
            )
        )

    return AutoMLResult(
        tuned_models=tuned,
        total_trials=total_trials,
        search_budget_per_model=n_trials_per_model,
        cv_folds=effective_folds,
    )


__all__ = [
    "TunedModel",
    "AutoMLResult",
    "tune_all_models",
    "_MODEL_SPECS",
]