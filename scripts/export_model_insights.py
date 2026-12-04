"""Export aggregate diagnostics and scored scenarios from the registered artifact."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import calibration_curve
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_recall_curve, roc_curve
from sklearn.pipeline import make_pipeline

from hotel_studio.prediction import BookingInput, CancellationPredictor
from hotel_studio.settings import load_settings
from hotel_studio.training import features, metrics, split


def points(x, y):
    positions = np.linspace(0, len(x) - 1, min(101, len(x)), dtype=int)
    return [{"x": float(x[i]), "y": float(y[i])} for i in positions]


def diagnostic(y, probabilities):
    fpr, tpr, _ = roc_curve(y, probabilities)
    precision, recall, _ = precision_recall_curve(y, probabilities)
    observed, predicted = calibration_curve(y, probabilities, n_bins=10)
    return {
        "metrics": metrics(y, probabilities),
        "roc": points(fpr, tpr),
        "pr": points(recall[::-1], precision[::-1]),
        "calibration": points(predicted, observed),
        "confusion": confusion_matrix(y, probabilities >= 0.5, labels=[0, 1]).tolist(),
    }


def main():
    root = Path("data/local/models")
    registered = json.loads((root / "registry.json").read_bytes())
    report = json.loads((root / "metrics.json").read_bytes())
    path = root / "decision-models.joblib"
    predictor = CancellationPredictor.from_trusted_file(path, registered["version"])
    bundle = joblib.load(path)
    train, calibration, holdout = split(
        pd.read_parquet("data/local/bookings.parquet").sort_values("booked_at")
    )
    baseline = make_pipeline(clone(bundle["encoder"]), LogisticRegression(max_iter=300))
    baseline.fit(features(train), train.canceled)
    raw = bundle["classifier"].predict(
        bundle["encoder"].transform(features(holdout)), raw_score=True
    )
    models = {
        "Logistic regression": diagnostic(
            holdout.canceled, baseline.predict_proba(features(holdout))[:, 1]
        ),
        "Calibrated LightGBM": diagnostic(
            holdout.canceled,
            bundle["calibrator"].predict_proba(raw.reshape(-1, 1))[:, 1],
        ),
    }
    for name, key in (
        ("Logistic regression", "logistic"),
        ("Calibrated LightGBM", "calibrated_lightgbm"),
    ):
        for metric, value in models[name]["metrics"].items():
            if not np.isclose(value, report["cancellation"][key][metric], atol=0.0002):
                raise ValueError(
                    f"Recomputed {name} {metric} does not match the verified report"
                )
    examples = [
        BookingInput(days, nights, 2, 0, hotel, 9)
        for hotel in load_settings().hotels.values()
        for days in (3, 14, 30, 60, 120)
        for nights in (1, 3, 7)
    ]
    Path("ui/data/model-insights.json").write_text(
        json.dumps(
            {
                "models": models,
                "splits": [len(train), len(calibration), len(holdout)],
                "profiles": [
                    {
                        "hotel": row.hotel_id,
                        "days": row.lead_time,
                        "nights": row.nights,
                        "risk": risk,
                    }
                    for row, risk in zip(
                        examples, predictor.predict_batch(examples), strict=True
                    )
                ],
                "shap": report["cancellation"]["shap_mean_absolute"],
                "forecast": report["forecast"],
                "registered": {
                    "name": registered["name"],
                    "version": registered["model_version"],
                },
            },
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
