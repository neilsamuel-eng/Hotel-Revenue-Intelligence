"""Infrastructure adapters for historical facts and registered decision models."""

import json
import os
from hashlib import sha256
from dataclasses import asdict, replace
from datetime import date
from functools import cached_property
from pathlib import Path

import duckdb
import pandas as pd

from .model_registry import LocalModelRegistry
from .prediction import BookingInput, CancellationPredictor
from .settings import Settings
from .simulation import Booking, Policy, Strategy, compare, optimize
from .warehouse import DuckDBRevenueWarehouse


class HistoricalAnalytics:
    def __init__(self, root: Path, settings: Settings):
        self.root, self.settings = root, settings
        self.warehouse = DuckDBRevenueWarehouse(root / "hotel.duckdb")

    def summary(self, hotel: str, start: date, end: date) -> dict:
        return {
            "rows": [
                asdict(row) for row in self.warehouse.daily_revenue(hotel, start, end)
            ],
            "source": "warehouse:hotel_stay_metrics",
            "historical": True,
        }

    @cached_property
    def channels(self) -> pd.DataFrame:
        raw = pd.read_csv(
            self.root.parent / "raw/hotel_bookings.csv",
            usecols=["distribution_channel"],
        )
        raw["booking_id"] = "hbd-" + raw.index.astype(str)
        return raw

    def bookings(self, hotel: str, stay: date, limit: int = 20) -> dict:
        with duckdb.connect(str(self.root / "hotel.duckdb"), read_only=True) as conn:
            catalog = (
                conn.execute("SELECT current_database()")
                .fetchone()[0]
                .replace('"', '""')
            )
            result = conn.execute(
                f"""SELECT booking_id, lead_time, nights, canceled FROM "{catalog}".hotel.fct_bookings
                   WHERE hotel_id=? AND arrival=? ORDER BY booking_id LIMIT ?""",
                [hotel, stay, limit],
            )
            columns = [item[0] for item in result.description]
            rows = [dict(zip(columns, row, strict=True)) for row in result.fetchall()]
        return {"rows": rows, "source": "warehouse:fct_bookings", "historical": True}

    def channel_revenue(self, hotel: str, start: date | None, end: date | None) -> dict:
        with duckdb.connect(str(self.root / "hotel.duckdb"), read_only=True) as conn:
            conn.register("booking_channels", self.channels)
            catalog = (
                conn.execute("SELECT current_database()")
                .fetchone()[0]
                .replace('"', '""')
            )
            result = conn.execute(
                f"""WITH cohort AS (
                    SELECT COALESCE(NULLIF(c.distribution_channel, ''), 'Unknown') AS channel,
                        arrival, observed_room_revenue
                    FROM "{catalog}".hotel.fct_bookings f LEFT JOIN booking_channels c USING (booking_id)
                    WHERE f.hotel_id = ? AND (? IS NULL OR arrival >= ?)
                        AND (? IS NULL OR arrival <= ?)
                )
                SELECT channel, count(*) AS bookings,
                    round(coalesce(sum(observed_room_revenue), 0), 2) AS revenue,
                    min(min(arrival)) OVER () AS first_arrival,
                    max(max(arrival)) OVER () AS last_arrival
                FROM cohort GROUP BY channel ORDER BY revenue DESC, channel""",
                [hotel, start, start, end, end],
            ).fetchall()
        rows = [
            {"channel": channel, "bookings": bookings, "revenue": float(revenue)}
            for channel, bookings, revenue, _, _ in result
        ]
        return {
            "rows": rows,
            "hotel": hotel,
            "start": (start or result[0][3]).isoformat() if result else None,
            "end": (end or result[0][4]).isoformat() if result else None,
            "currency": "EUR",
            "basis": "Arrival-date cohorts. Revenue covers full stays; booking counts include cancellations.",
            "source": "warehouse:fct_bookings+licensed_channel_labels",
        }

    def inventory(self, hotel: str) -> dict:
        return {
            "hotel": hotel,
            "capacity": self.settings.conference["capacity"],
            "source": "policy:synthetic_inventory",
            "synthetic": True,
        }

    def market(self, hotel: str, stay: date) -> dict:
        source = self.root / "models/metrics.json"
        scenario = json.loads(source.read_bytes())["forecast"]["scenario_forecast"]
        matches = (
            stay.isoformat() == scenario["arrival_date"]
            and hotel == self.settings.conference_hotel_id
        )
        return {
            "event": "conference weekend" if matches else None,
            "competitor_rate": self.settings.conference["competitor_rate"]
            if matches
            else None,
            "source": "scenario:synthetic_conference",
            "synthetic": True,
        }


class DecisionModels:
    def __init__(self, root: Path, settings: Settings):
        self.root, self.settings = root, settings

    @cached_property
    def metadata(self) -> dict:
        path = self.root / "models"
        if os.getenv("HOTEL_PORTABLE_MODELS") == "1":
            selected = json.loads((path / "serving.json").read_bytes())
            report = (path / "metrics.json").read_bytes()
            if sha256(report).hexdigest() != selected["metrics_sha256"]:
                raise ValueError("Packaged model report checksum mismatch")
            return {
                "name": selected["name"],
                "version": selected["model_version"],
                "report": json.loads(report),
                "sha256": selected["sha256"],
            }

        selected = json.loads((path / "registry.json").read_bytes())
        registry = LocalModelRegistry(path / "registry")
        version = registry.client.get_model_version(
            selected["name"], selected["model_version"]
        )
        report = registry.client.download_artifacts(version.run_id, "metrics.json")
        return {
            "name": version.name,
            "version": str(version.version),
            "report": json.loads(Path(report).read_bytes()),
        }

    @cached_property
    def predictor(self):
        if os.getenv("HOTEL_PORTABLE_MODELS") == "1":
            return CancellationPredictor.from_trusted_file(
                self.root / "models/decision-models.joblib", self.metadata["sha256"]
            )
        return LocalModelRegistry(self.root / "models/registry").load(
            self.metadata["name"], self.metadata["version"]
        )

    def cancellation(
        self,
        hotel: str,
        stay: date,
        inputs: list[BookingInput] | None = None,
    ) -> dict:
        synthetic = inputs is None
        if inputs is None:
            inputs = [
                BookingInput(
                    row["lead_time"],
                    row["nights"],
                    row["adults"],
                    row["children"],
                    hotel,
                    stay.month,
                )
                for row in self.settings.conference["synthetic_bookings"]
            ]
        return {
            "probabilities": self.predictor.predict_batch(inputs),
            "source": self.model_source,
            "synthetic_inputs": synthetic,
        }

    @property
    def model_source(self) -> str:
        return f"mlflow:{self.metadata['name']}/{self.metadata['version']}"

    def forecast(self, hotel: str, stay: date) -> dict:
        projection = self.metadata["report"]["forecast"]["scenario_forecast"]
        if (
            hotel != self.settings.conference_hotel_id
            or stay.isoformat() != projection["arrival_date"]
        ):
            return {"available": False, "source": self.model_source}
        return {"available": True, **projection, "source": self.model_source}

    def shap(self) -> dict:
        return {
            "global_mean_absolute_shap": self.metadata["report"]["cancellation"][
                "shap_mean_absolute"
            ],
            "source": self.model_source,
            "scope": "holdout_global",
        }

    def policy(self, scenario: str) -> Policy:
        row = self.settings.conference
        policy = Policy(**{name: row[name] for name in Policy.__dataclass_fields__})
        if scenario == "competitor":
            return replace(policy, reference_rate=row["competitor_rate"])
        return policy

    def optimize(self, hotel: str, stay: date, scenario: str) -> dict:
        demand = self.forecast(hotel, stay)
        if not demand["available"]:
            raise ValueError("No scoped forecast")
        policy = self.policy(scenario)
        row = self.settings.conference
        probabilities = self.cancellation(hotel, stay)["probabilities"]
        existing = [
            Booking(rate, p)
            for rate, p in zip(row["existing_rates"], probabilities, strict=True)
        ]
        cancellation = probabilities[0]
        if scenario == "cancellation_shock":
            cancellation = min(1, cancellation + row["cancellation_shock"])
        args = (
            existing,
            max(0, demand["bookings"] - len(existing)),
            cancellation,
            policy,
        )
        result = optimize(
            *args,
            sorted(
                {
                    policy.min_rate,
                    policy.reference_rate,
                    policy.max_rate,
                    row["competitor_rate"],
                }
            ),
            range(policy.capacity, policy.capacity + policy.max_extra_inventory + 1),
            seed=self.settings.seed,
        )
        baseline = compare(
            *args,
            [Strategy(policy.reference_rate, policy.capacity)],
            seed=self.settings.seed,
        )[0]
        return {
            "optimized": asdict(result),
            "baseline": asdict(baseline),
            "scenario": scenario,
            "date": stay.isoformat(),
            "hotel": hotel,
            "source": self.model_source,
            "currency": self.settings.default_currency,
            "synthetic_elasticity": True,
            "existing_rates_fixed": True,
        }
