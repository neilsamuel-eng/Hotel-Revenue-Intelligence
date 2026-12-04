"""Regress the chronology and preprocessing boundaries of cancellation tuning."""

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from hotel_studio.training import features, fit_cancellation, split, tuning_split


def test_tuning_preprocessing_uses_only_eligible_fold_rows(monkeypatch):
    days = 240
    booked = pd.date_range("2016-01-01", periods=days).repeat(4)
    row = np.arange(len(booked))
    frame = pd.DataFrame(
        {
            "booked_at": booked,
            "label_available_at": booked + pd.to_timedelta(1 + row % 7, unit="D"),
            "hotel_id": np.where(row % 2, "resort", "city"),
            "lead_time": row,
            "nights": 1 + row % 4,
            "adults": 2,
            "children": 0,
            "month": booked.month,
            "canceled": row % 2,
        }
    )
    outer_train, calibration, holdout = split(frame)
    inner_train, validation = tuning_split(outer_train)
    assert inner_train.label_available_at.max() < validation.booked_at.min()
    assert outer_train.label_available_at.max() < calibration.booked_at.min()
    assert calibration.label_available_at.max() < holdout.booked_at.min()
    observed = []
    fit = StandardScaler.fit

    def record_fit(self, X, y=None, sample_weight=None):
        observed.append(set(X["lead_time"]))
        return fit(self, X, y=y, sample_weight=sample_weight)

    monkeypatch.setattr(StandardScaler, "fit", record_fit)
    _, report = fit_cancellation(frame, seed=42, trials=2)
    assert observed == [
        set(features(inner_train)["lead_time"]),
        set(features(outer_train)["lead_time"]),
    ]
    assert report["tuning_fold_counts"] == {
        "fit": len(inner_train),
        "validation": len(validation),
    }
