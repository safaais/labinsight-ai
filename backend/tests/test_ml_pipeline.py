from app.ml.pipeline import patient_level_split, train_and_evaluate
from app.services.synthetic_data import BMP_FEATURES, BMP_TARGET_DEFAULT, generate_bmp_dataset


def test_generate_bmp_dataset_shape():
    df = generate_bmp_dataset(n_patients=50, seed=1)
    assert len(df) > 0
    for col in BMP_FEATURES + [BMP_TARGET_DEFAULT]:
        assert col in df.columns
    assert df["is_synthetic"].all()


def test_patient_level_split_no_patient_overlap():
    df = generate_bmp_dataset(n_patients=100, visits_per_patient_range=(2, 4), seed=2)
    train_df, test_df = patient_level_split(df, test_size=0.25, seed=2)

    train_patients = set(train_df["patient_id"])
    test_patients = set(test_df["patient_id"])

    assert train_patients.isdisjoint(test_patients), "Patient-level split leaked a patient across train/test"
    assert len(train_df) + len(test_df) == len(df)


def test_train_and_evaluate_produces_reasonable_metrics():
    df = generate_bmp_dataset(n_patients=300, seed=3)
    run = train_and_evaluate(df, BMP_TARGET_DEFAULT, BMP_FEATURES)

    assert len(run.trained_models) == 3
    for m in run.trained_models:
        assert m.mae >= 0
        assert m.rmse >= 0
        # R2 can be negative for a bad model, but should not be absurd for
        # this well-behaved synthetic relationship
        assert m.r2 > 0.1

    assert run.best_model.mae == min(m.mae for m in run.trained_models)
