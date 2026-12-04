"""Write reproducible conference-weekend simulation evidence."""

import json
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path

from .model_registry import LocalModelRegistry
from .prediction import BookingInput
from .settings import load_settings
from .simulation import Booking, Policy, Strategy, compare, optimize


def main() -> None:
    root = Path("data/local")
    settings = load_settings()
    row = settings.conference
    policy = Policy(**{name: row[name] for name in Policy.__dataclass_fields__})
    registry = json.loads((root / "models/registry.json").read_text(encoding="utf-8"))
    model = LocalModelRegistry(root / "models/registry").load(
        registry["name"], registry["model_version"]
    )
    hotel_id = settings.conference_hotel_id
    metrics = json.loads((root / "models/metrics.json").read_text(encoding="utf-8"))
    prediction = metrics["forecast"]["scenario_forecast"]
    arrival = date.fromisoformat(prediction["arrival_date"])
    inputs = [
        BookingInput(
            household["lead_time"],
            household["nights"],
            household["adults"],
            household["children"],
            hotel_id,
            arrival.month,
        )
        for household in row["synthetic_bookings"]
    ]
    probabilities = model.predict_batch(inputs)
    existing = [
        Booking(rate=float(rate), cancel_probability=probabilities[index])
        for index, rate in enumerate(row["existing_rates"])
    ]
    demand = max(0.0, float(prediction["bookings"]) - len(existing))
    price_points = sorted(
        {
            policy.min_rate,
            policy.reference_rate,
            policy.max_rate,
            float(row["competitor_rate"]),
        }
    )
    limits = range(policy.capacity, policy.capacity + policy.max_extra_inventory + 1)
    scenarios = {}
    for name, active, cancellation in (
        ("conference", policy, probabilities[0]),
        (
            "cancellation_shock",
            policy,
            min(1.0, probabilities[0] + float(row["cancellation_shock"])),
        ),
        (
            "competitor_rate",
            replace(policy, reference_rate=float(row["competitor_rate"])),
            probabilities[0],
        ),
    ):
        best = optimize(
            existing,
            demand,
            cancellation,
            active,
            price_points,
            limits,
            seed=settings.seed,
        )
        baseline = compare(
            existing,
            demand,
            cancellation,
            active,
            [Strategy(active.reference_rate, active.capacity)],
            seed=settings.seed,
        )[0]
        scenarios[name] = {
            "baseline": asdict(baseline),
            "optimized": asdict(best),
            "counterfactual_net_difference": best.expected_net_revenue
            - baseline.expected_net_revenue,
        }
    (root / "scenarios.json").write_text(
        json.dumps(
            {
                "currency": settings.default_currency,
                "demand_proxy": demand,
                "arrival_date": prediction["arrival_date"],
                "existing_rates_are_fixed": True,
                "provenance": "Arrival-cohort forecast and fitted cancellation probabilities; synthetic policy and price response.",
                "causal_uplift_claim": False,
                "scenarios": scenarios,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
