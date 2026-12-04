"""Train and assess decision-time models using chronological splits."""

import argparse
import hashlib
import json
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import optuna
import pandas as pd
import shap
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    mean_absolute_error,
    roc_auc_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .bookings import BOOKING_FEATURES
from .model_registry import LocalModelRegistry
from .settings import load_settings


def features(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.loc[:, list(BOOKING_FEATURES)]


def metrics(y: pd.Series, probability: np.ndarray) -> dict[str, float]:
    return {
        "pr_auc": float(average_precision_score(y, probability)),
        "roc_auc": float(roc_auc_score(y, probability)),
        "brier": float(brier_score_loss(y, probability)),
    }


def split(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    dates = sorted(frame.booked_at.drop_duplicates())
    first, second = dates[int(len(dates) * 0.72)], dates[int(len(dates) * 0.87)]
    train = frame[(frame.booked_at < first) & (frame.label_available_at < first)]
    calibration = frame[
        (frame.booked_at >= first)
        & (frame.booked_at < second)
        & (frame.label_available_at < second)
    ]
    holdout = frame[frame.booked_at >= second]
    if any(part.canceled.nunique() < 2 for part in (train, calibration, holdout)):
        raise ValueError("Chronological partitions must contain both outcomes")
    return train, calibration, holdout


def tuning_split(train: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    cutoff = train.booked_at.iloc[int(len(train) * 0.82)]
    return (
        train[(train.booked_at < cutoff) & (train.label_available_at < cutoff)],
        train[train.booked_at >= cutoff],
    )


def fit_cancellation(frame: pd.DataFrame, seed: int, trials: int) -> tuple[dict, dict]:
    train, calibration, holdout = split(frame.sort_values("booked_at"))
    x_train, x_cal, x_test = map(features, (train, calibration, holdout))
    numeric = [name for name in BOOKING_FEATURES if name != "hotel_id"]

    def encoder() -> ColumnTransformer:
        return ColumnTransformer(
            [
                (
                    "hotel",
                    OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                    ["hotel_id"],
                ),
                ("numbers", StandardScaler(), numeric),
            ]
        )

    inner_train, inner_eval = tuning_split(train)
    tuning_encoder = encoder()
    tune_fit = tuning_encoder.fit_transform(features(inner_train))
    tune_validation = tuning_encoder.transform(features(inner_eval))

    def objective(trial: optuna.Trial) -> float:
        model = lgb.LGBMClassifier(
            n_estimators=trial.suggest_int("n_estimators", 70, 170, step=50),
            num_leaves=trial.suggest_int("num_leaves", 15, 47, step=16),
            random_state=seed,
            n_jobs=2,
            verbosity=-1,
        )
        model.fit(tune_fit, inner_train.canceled)
        return float(
            average_precision_score(
                inner_eval.canceled,
                model.predict_proba(tune_validation)[:, 1],
            )
        )

    study = optuna.create_study(
        direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed)
    )
    study.optimize(objective, n_trials=trials)

    preprocess = encoder()
    baseline = make_pipeline(preprocess, LogisticRegression(max_iter=300))
    baseline.fit(x_train, train.canceled)
    encoded_train = preprocess.transform(x_train)
    encoded_cal = preprocess.transform(x_cal)
    encoded_test = preprocess.transform(x_test)
    model = lgb.LGBMClassifier(
        **study.best_params, random_state=seed, n_jobs=2, verbosity=-1
    )
    model.fit(encoded_train, train.canceled)
    calibrator = LogisticRegression().fit(
        model.predict(encoded_cal, raw_score=True).reshape(-1, 1), calibration.canceled
    )
    scored = calibrator.predict_proba(
        model.predict(encoded_test, raw_score=True).reshape(-1, 1)
    )[:, 1]
    explanations = shap.TreeExplainer(model)(encoded_test[:128], check_additivity=False)
    importance = dict(
        zip(
            preprocess.get_feature_names_out(),
            np.abs(explanations.values).mean(axis=0).tolist(),
            strict=True,
        )
    )
    drift = {}
    for name in numeric:
        lo, hi = train[name].quantile([0.05, 0.95])
        drift[name] = {
            "train_mean": float(train[name].mean()),
            "holdout_mean": float(holdout[name].mean()),
            "holdout_outside_train_p05_p95": float(
                ((holdout[name] < lo) | (holdout[name] > hi)).mean()
            ),
        }
    return {"encoder": preprocess, "classifier": model, "calibrator": calibrator}, {
        "logistic": metrics(holdout.canceled, baseline.predict_proba(x_test)[:, 1]),
        "calibrated_lightgbm": metrics(holdout.canceled, scored),
        "uncalibrated_lightgbm": metrics(
            holdout.canceled, model.predict_proba(encoded_test)[:, 1]
        ),
        "partitions": [
            {
                "count": len(part),
                "positive_rate": float(part.canceled.mean()),
                "first": str(part.booked_at.min()),
                "last": str(part.booked_at.max()),
            }
            for part in (train, calibration, holdout)
        ],
        "shap_mean_absolute": importance,
        "drift": drift,
        "trials": trials,
        "tuning_fold_counts": {"fit": len(inner_train), "validation": len(inner_eval)},
        "best_params": study.best_params,
    }


def forecast_features(frame: pd.DataFrame) -> pd.DataFrame:
    daily = (
        frame.groupby(pd.Grouper(key="arrival", freq="D"))
        .size()
        .rename("count")
        .to_frame()
    )
    # One future stay date uses only previously observed arrival cohorts.
    daily.loc[daily.index.max() + pd.Timedelta(days=1), "count"] = np.nan
    daily["weekday"] = daily.index.dayofweek
    daily["month"] = daily.index.month
    daily["lag7"] = daily["count"].shift(7)
    daily["lag14"] = daily["count"].shift(14)
    daily["average28"] = daily["count"].shift(1).rolling(28, min_periods=28).mean()
    return daily.dropna(subset=["average28"])


def fit_forecast(frame: pd.DataFrame, seed: int) -> tuple[dict, dict]:
    daily = forecast_features(frame)
    labeled = daily[daily["count"].notna()]
    train, validation, test = (
        labeled.iloc[:-112],
        labeled.iloc[-112:-56],
        labeled.iloc[-56:],
    )
    predictors = ["weekday", "month", "lag7", "lag14", "average28"]
    model = HistGradientBoostingRegressor(max_iter=150, random_state=seed).fit(
        train[predictors], train["count"]
    )
    tree_validation = np.maximum(0, model.predict(validation[predictors]))
    selected = (
        "hist_gradient"
        if mean_absolute_error(validation["count"], tree_validation)
        < mean_absolute_error(validation["count"], validation.lag7)
        else "seasonal_naive"
    )
    forecast = {
        "holdout_days": len(test),
        "selection": selected,
        "grain": "daily arrival cohorts for the configured conference hotel",
    }
    for name, values in {
        "seasonal_naive": test.lag7,
        "hist_gradient": np.maximum(0, model.predict(test[predictors])),
    }.items():
        error = mean_absolute_error(test["count"], values)
        forecast[name] = {
            "mae": float(error),
            "wape": float(error * len(test) / test["count"].sum()),
        }
    model.fit(labeled[predictors], labeled["count"])
    future = daily.iloc[[-1]]
    quantity = (
        float(future.lag7.iloc[0])
        if selected == "seasonal_naive"
        else float(max(0, model.predict(future[predictors])[0]))
    )
    forecast["scenario_forecast"] = {
        "arrival_date": str(future.index[0].date()),
        "bookings": quantity,
    }
    return {
        "estimator": model,
        "predictors": predictors,
        "selection": selected,
    }, forecast


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, default=Path("data/local/bookings.parquet"))
    cli.add_argument("--output", type=Path, default=Path("data/local/models"))
    cli.add_argument("--trials", type=int, default=4, choices=range(1, 11))
    args = cli.parse_args()
    settings = load_settings()
    frame = pd.read_parquet(args.data)
    artifact, cancellation = fit_cancellation(frame, settings.seed, args.trials)
    forecast, demand = fit_forecast(
        frame[frame.hotel_id == settings.conference_hotel_id], settings.seed
    )
    args.output.mkdir(parents=True, exist_ok=True)
    blob = args.output / "decision-models.joblib"
    joblib.dump({**artifact, "forecast": forecast, "schema": 1}, blob)
    restored = joblib.load(blob)
    sample = features(frame.iloc[:5])

    def predict(bundle: dict) -> np.ndarray:
        return bundle["classifier"].predict(
            bundle["encoder"].transform(sample), raw_score=True
        )

    np.testing.assert_allclose(predict(artifact), predict(restored))
    results = {
        "cancellation": cancellation,
        "forecast": demand,
        "version": hashlib.sha256(blob.read_bytes()).hexdigest(),
        "artifact_reload": "PASS",
        "observational_data": True,
    }
    (args.output / "metrics.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )
    registry = LocalModelRegistry(args.output / "registry")
    published = registry.publish(
        blob,
        args.output / "metrics.json",
        results["version"],
        params={"seed": settings.seed, "trials": args.trials},
        metrics={
            f"cancellation_{key}": value
            for key, value in cancellation["calibrated_lightgbm"].items()
        },
    )
    (args.output / "registry.json").write_text(
        json.dumps(
            {
                "name": published.name,
                "model_version": published.version,
                "version": published.sha256,
                "tracking_run": published.run_id,
                "artifact": blob.name,
                "status": "candidate",
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
