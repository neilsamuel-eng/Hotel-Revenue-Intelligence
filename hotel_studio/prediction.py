"""Typed prediction service with integrity-checked local model loading."""

from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from typing import Iterable

import joblib
import pandas as pd

from .bookings import BOOKING_FEATURES


@dataclass(frozen=True)
class BookingInput:
    lead_time: int
    nights: int
    adults: int
    children: int
    hotel_id: str
    month: int

    def __post_init__(self) -> None:
        if (
            min(self.lead_time, self.nights, self.adults, self.children) < 0
            or not self.hotel_id
            or not 1 <= self.month <= 12
        ):
            raise ValueError("Invalid booking-time input")


class CancellationPredictor:
    def __init__(self, bundle: dict):
        if bundle.get("schema") != 1:
            raise ValueError("Unsupported prediction schema")
        self._bundle = bundle

    @classmethod
    def from_trusted_file(
        cls, path: Path, expected_sha256: str
    ) -> "CancellationPredictor":
        if sha256(path.read_bytes()).hexdigest() != expected_sha256:
            raise ValueError("Model artifact checksum mismatch")
        return cls(joblib.load(path))

    def predict_batch(self, bookings: Iterable[BookingInput]) -> list[float]:
        rows = [asdict(item) for item in bookings]
        if not rows:
            return []
        frame = pd.DataFrame(rows, columns=BOOKING_FEATURES)
        encoded = self._bundle["encoder"].transform(frame)
        scores = self._bundle["classifier"].predict(encoded, raw_score=True)
        return (
            self._bundle["calibrator"]
            .predict_proba(scores.reshape(-1, 1))[:, 1]
            .tolist()
        )

    def predict(self, booking: BookingInput) -> float:
        return self.predict_batch([booking])[0]
