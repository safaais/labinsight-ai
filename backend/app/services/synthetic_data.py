"""
Synthetic Basic Metabolic Panel (BMP) data generator.

IMPORTANT: This data is entirely synthetic. It is generated to have
plausible-looking correlations between electrolytes and Creatinine so the
ML pipeline has something realistic-shaped to train against, but it is NOT
derived from real patient records and must never be treated as clinical
evidence. Every record and every API response that includes it is tagged
`is_synthetic=True` / `"synthetic": true`.

Real research use should replace this module's output with a credentialed
MIMIC-IV extract — see /data/README.md.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

BMP_REFERENCE_RANGES = {
    "Sodium": {"low": 136.0, "high": 145.0, "unit": "mmol/L"},
    "Potassium": {"low": 3.5, "high": 5.1, "unit": "mmol/L"},
    "Chloride": {"low": 98.0, "high": 107.0, "unit": "mmol/L"},
    "CO2": {"low": 23.0, "high": 29.0, "unit": "mmol/L"},
    "BUN": {"low": 7.0, "high": 20.0, "unit": "mg/dL"},
    "Glucose": {"low": 70.0, "high": 100.0, "unit": "mg/dL"},
    "Creatinine": {"low": 0.6, "high": 1.3, "unit": "mg/dL"},
}

BMP_FEATURES = ["Sodium", "Potassium", "Chloride", "CO2", "BUN", "Glucose"]
BMP_TARGET_DEFAULT = "Creatinine"


def generate_bmp_dataset(
    n_patients: int = 300,
    visits_per_patient_range: tuple[int, int] = (1, 4),
    seed: int = 42,
) -> pd.DataFrame:
    """
    Generate a synthetic wide-format BMP dataset: one row per (patient, visit).

    The relationships are deliberately non-deterministic (unlike e.g.
    Hematocrit-from-Hemoglobin, which is close to an algebraic identity and
    was rejected in the dataset investigation as a leakage risk). Creatinine
    here is a noisy function of BUN, Potassium, and age, with substantial
    random variance, so a model has to learn a genuine (if imperfect)
    statistical relationship rather than recover a formula.
    """
    rng = np.random.default_rng(seed)
    rows = []

    for i in range(n_patients):
        patient_id = f"SYN{i:04d}"
        age = rng.integers(18, 90)
        # A latent "renal function" trait per patient drives correlated visits
        renal_trait = rng.normal(0, 1)
        n_visits = rng.integers(visits_per_patient_range[0], visits_per_patient_range[1] + 1)
        base_time = datetime(2024, 1, 1) + timedelta(days=int(rng.integers(0, 365)))

        for v in range(n_visits):
            timestamp = base_time + timedelta(days=90 * v + int(rng.integers(0, 10)))

            sodium = rng.normal(140, 3)
            potassium = rng.normal(4.2, 0.4) + 0.05 * renal_trait
            chloride = rng.normal(103, 3)
            co2 = rng.normal(26, 2)
            bun = max(3.0, rng.normal(14, 5) + 2.5 * renal_trait + 0.05 * (age - 50))
            glucose = max(60.0, rng.normal(95, 15))

            creatinine = (
                0.75
                + 0.02 * (bun - 14)
                + 0.08 * (potassium - 4.2)
                + 0.15 * renal_trait
                + 0.003 * (age - 50)
                + rng.normal(0, 0.12)
            )
            creatinine = float(np.clip(creatinine, 0.3, 4.0))

            rows.append(
                {
                    "patient_id": patient_id,
                    "specimen_id": f"{patient_id}-V{v}",
                    "timestamp": timestamp,
                    "age": int(age),
                    "Sodium": round(float(sodium), 1),
                    "Potassium": round(float(potassium), 2),
                    "Chloride": round(float(chloride), 1),
                    "CO2": round(float(co2), 1),
                    "BUN": round(float(bun), 1),
                    "Glucose": round(float(glucose), 1),
                    "Creatinine": round(creatinine, 2),
                    "is_synthetic": True,
                }
            )

    df = pd.DataFrame(rows)
    return df


def dataset_to_long_records(df: pd.DataFrame) -> list[dict]:
    """Convert the wide synthetic dataframe into long-format lab result dicts,
    matching the LabResultRecord schema shape (minus id/status, added by the
    data service)."""
    records = []
    for _, row in df.iterrows():
        for test in BMP_FEATURES + [BMP_TARGET_DEFAULT]:
            ref = BMP_REFERENCE_RANGES[test]
            records.append(
                {
                    "id": str(uuid.uuid4()),
                    "patient_id": row["patient_id"],
                    "timestamp": row["timestamp"],
                    "test_name": test,
                    "standardized_test_name": test,
                    "value": float(row[test]),
                    "unit": ref["unit"],
                    "reference_low": ref["low"],
                    "reference_high": ref["high"],
                    "specimen_type": "blood",
                    "source": "synthetic_demo",
                    "is_synthetic": True,
                }
            )
    return records
