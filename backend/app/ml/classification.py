"""
Threshold-based classification metrics derived from a regression model.

Rationale
---------
Regression models predict continuous values (e.g. Creatinine = 0.87 mg/dL).
Clinical review often asks a different, binary question: "is this value
outside the reference interval?" That question can be evaluated with
standard classification metrics — accuracy, precision, recall, F1 — by
binarizing both the true and predicted values at a threshold.

For a target like Creatinine with reference range [0.6, 1.3] mg/dL, the
natural threshold is the reference upper limit (1.3). The resulting
metrics then describe how well the model separates "above reference" from
"within reference" — a useful complement to MAE/RMSE/R² which describe
numerical accuracy.

This module is deliberately separate from pipeline.py: classification
metrics are a downstream concern that consumes the (y_true, y_pred) pair
produced by any trained regressor. It does not depend on which model was
chosen.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)


@dataclass
class ClassificationMetrics:
    """Classification-style metrics derived from a regression model."""
    threshold: float
    n_total: int
    n_positive_true: int
    n_positive_pred: int
    accuracy: float
    precision: float
    recall: float
    f1: float
    true_negative: int
    false_positive: int
    false_negative: int
    true_positive: int

    def to_dict(self) -> dict:
        return {
            "threshold": round(self.threshold, 3),
            "n_total": self.n_total,
            "n_positive_true": self.n_positive_true,
            "n_positive_pred": self.n_positive_pred,
            "accuracy": round(self.accuracy, 4),
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1": round(self.f1, 4),
            "confusion_matrix": {
                "true_negative": self.true_negative,
                "false_positive": self.false_positive,
                "false_negative": self.false_negative,
                "true_positive": self.true_positive,
            },
        }


def compute_classification_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    threshold: float,
) -> ClassificationMetrics:
    """
    Binarize `y_true` and `y_pred` at `threshold`, then compute standard
    classification metrics.

    A value is considered "positive" (class 1) when it is strictly greater
    than the threshold. This matches the convention used elsewhere in the
    project: a lab value above the reference upper limit is flagged "high".

    `zero_division=0` avoids scikit-learn warnings when a class is absent
    from the predictions (e.g. no predicted positives), returning 0.0 for
    precision/recall in that case. This is safer for reporting than an
    undefined value.
    """
    y_true_bin = (y_true > threshold).astype(int)
    y_pred_bin = (y_pred > threshold).astype(int)

    cm = confusion_matrix(y_true_bin, y_pred_bin, labels=[0, 1])
    if cm.size == 4:
        tn, fp, fn, tp = cm.ravel()
    else:
        # Degenerate case: only one class present in both arrays.
        tn = fp = fn = tp = 0

    return ClassificationMetrics(
        threshold=float(threshold),
        n_total=int(len(y_true_bin)),
        n_positive_true=int(y_true_bin.sum()),
        n_positive_pred=int(y_pred_bin.sum()),
        accuracy=float(accuracy_score(y_true_bin, y_pred_bin)),
        precision=float(precision_score(y_true_bin, y_pred_bin, zero_division=0)),
        recall=float(recall_score(y_true_bin, y_pred_bin, zero_division=0)),
        f1=float(f1_score(y_true_bin, y_pred_bin, zero_division=0)),
        true_negative=int(tn),
        false_positive=int(fp),
        false_negative=int(fn),
        true_positive=int(tp),
    )


__all__ = [
    "ClassificationMetrics",
    "compute_classification_metrics",
]