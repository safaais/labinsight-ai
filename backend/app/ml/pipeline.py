"""
Baseline and AutoML-enabled ML pipelines for lab-value prediction.

Deliberately uses interpretable baseline models (Ridge, Random Forest,
Gradient Boosting) rather than deep learning, per the project rule:
"do not add neural networks just to make the project look more AI." The
dataset size and tabular structure don't justify anything heavier.

Patient-level splitting is mandatory here: a random row-level split
would leak information across a patient's repeated visits into both
train and test sets.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupShuffleSplit

from app.ml.automl_optimizer import (
    AutoMLResult,
    _MODEL_SPECS,
    tune_all_models,
)


MODEL_REGISTRY = {
    "Ridge Regression": lambda: Ridge(alpha=1.0, random_state=42),
    "Random Forest": lambda: RandomForestRegressor(
        n_estimators=200, max_depth=6, random_state=42
    ),
    "Gradient Boosting": lambda: GradientBoostingRegressor(
        n_estimators=150, max_depth=3, learning_rate=0.05, random_state=42
    ),
}


@dataclass
class TrainedModel:
    name: str
    model: object
    mae: float
    rmse: float
    r2: float


@dataclass
class TrainingRun:
    target: str
    features: list[str]
    trained_models: list[TrainedModel]
    best_model: TrainedModel
    x_test_sample: pd.DataFrame  # kept for later SHAP explanation
    y_test: np.ndarray           # kept for downstream classification metrics
    y_pred_best: np.ndarray      # predictions of best baseline model


def patient_level_split(
    df: pd.DataFrame,
    group_col: str = "patient_id",
    test_size: float = 0.2,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split so that no patient's rows appear in both train and test."""
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    train_idx, test_idx = next(splitter.split(df, groups=df[group_col]))
    return (
        df.iloc[train_idx].reset_index(drop=True),
        df.iloc[test_idx].reset_index(drop=True),
    )


def train_and_evaluate(
    df: pd.DataFrame, target: str, features: list[str]
) -> TrainingRun:
    """Baseline: train three fixed models and pick the best by MAE."""
    train_df, test_df = patient_level_split(df)

    x_train, y_train = train_df[features], train_df[target]
    x_test, y_test = test_df[features], test_df[target]

    trained: list[TrainedModel] = []
    for name, factory in MODEL_REGISTRY.items():
        model = factory()
        model.fit(x_train, y_train)
        preds = model.predict(x_test)

        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
        r2 = float(r2_score(y_test, preds))

        trained.append(TrainedModel(name=name, model=model, mae=mae, rmse=rmse, r2=r2))

    best = min(trained, key=lambda m: m.mae)
    best_preds = best.model.predict(x_test)

    return TrainingRun(
        target=target,
        features=features,
        trained_models=trained,
        best_model=best,
        x_test_sample=x_test,
        y_test=np.asarray(y_test),
        y_pred_best=np.asarray(best_preds),
    )


def predict_single(
    model: object, features: list[str], input_values: dict[str, float]
) -> float:
    row = pd.DataFrame([{f: input_values[f] for f in features}])
    return float(model.predict(row)[0])


# ---------------------------------------------------------------------------
# AutoML-enabled training
# ---------------------------------------------------------------------------


@dataclass
class AutoMLTrainingRun:
    """Extended training run that includes the tuned models."""
    target: str
    features: list[str]
    baseline: TrainingRun
    automl: AutoMLResult
    tuned_best_model: object       # re-fitted on full train set
    tuned_best_name: str
    tuned_test_mae: float
    tuned_test_rmse: float
    tuned_test_r2: float
    x_test_sample: pd.DataFrame
    y_test: np.ndarray
    y_pred_best: np.ndarray


def train_with_automl(
    df: pd.DataFrame,
    target: str,
    features: list[str],
    n_trials_per_model: int = 25,
) -> AutoMLTrainingRun:
    """
    Full AutoML training pipeline:

    1. Baseline models (no tuning) for reference.
    2. Optuna tuning for each model family using GroupKFold CV.
    3. Pick the best tuned config per family, refit on the full training set.
    4. Evaluate on the held-out test set with MAE / RMSE / R².
    """
    # Step 1: baseline (untuned)
    baseline_run = train_and_evaluate(df, target, features)

    # Step 2: recreate the exact same patient-level split
    train_df, test_df = patient_level_split(df)

    x_train = train_df[features].values
    y_train = train_df[target].values
    groups_train = train_df["patient_id"].values

    x_test = test_df[features].values
    y_test = test_df[target].values

    # Step 3: Optuna search
    automl_result = tune_all_models(
        x_train,
        y_train,
        groups_train,
        n_trials_per_model=n_trials_per_model,
    )

    # Step 4: refit best config of each family, evaluate on held-out test
    ctors = {name: ctor for name, _, ctor in _MODEL_SPECS}

    best_name = ""
    best_mae = float("inf")
    best_model = None

    for tuned in automl_result.tuned_models:
        ctor = ctors[tuned.name]
        model = ctor(**tuned.best_params)
        model.fit(x_train, y_train)
        preds = model.predict(x_test)
        mae = float(mean_absolute_error(y_test, preds))
        if mae < best_mae:
            best_mae = mae
            best_model = model
            best_name = tuned.name

    preds = best_model.predict(x_test)
    rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
    r2 = float(r2_score(y_test, preds))

    return AutoMLTrainingRun(
        target=target,
        features=features,
        baseline=baseline_run,
        automl=automl_result,
        tuned_best_model=best_model,
        tuned_best_name=best_name,
        tuned_test_mae=best_mae,
        tuned_test_rmse=rmse,
        tuned_test_r2=r2,
        x_test_sample=pd.DataFrame(x_test, columns=features),
        y_test=np.asarray(y_test),
        y_pred_best=np.asarray(preds),
    )