"""Validate source records and export the booking-time contract."""

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

import pandas as pd

from .settings import Settings, load_settings

BOOKING_FEATURES = ("lead_time", "nights", "adults", "children", "hotel_id", "month")
RAW_COLUMNS = set(
    "hotel is_canceled lead_time arrival_date_year arrival_date_month arrival_date_week_number arrival_date_day_of_month stays_in_weekend_nights stays_in_week_nights adults children babies meal country market_segment distribution_channel is_repeated_guest previous_cancellations previous_bookings_not_canceled reserved_room_type assigned_room_type booking_changes deposit_type agent company days_in_waiting_list customer_type adr required_car_parking_spaces total_of_special_requests reservation_status reservation_status_date".split()
)


def normalize(
    source: pd.DataFrame, settings: Settings, *, full: bool = True
) -> pd.DataFrame:
    if set(source.columns) != RAW_COLUMNS or (full and len(source) != 119390):
        raise ValueError("Unexpected Hotel Booking Demand source schema or count")
    hotel_id = source.hotel.map(settings.hotels)
    arrival = pd.to_datetime(
        source.arrival_date_year.astype(str)
        + "-"
        + source.arrival_date_month
        + "-"
        + source.arrival_date_day_of_month.astype(str),
        format="%Y-%B-%d",
        errors="raise",
    )
    lead = source.lead_time.astype("int64")
    nights = source.stays_in_weekend_nights + source.stays_in_week_nights
    if (
        hotel_id.isna().any()
        or not source.is_canceled.isin([0, 1]).all()
        or (lead < 0).any()
        or (nights < 0).any()
        or (source.adults < 0).any()
        or (source.children.dropna() < 0).any()
    ):
        raise ValueError("Source has invalid category, target, or numeric values")
    return pd.DataFrame(
        {
            "booking_id": source.index.map(lambda index: f"hbd-{index}"),
            "hotel_id": hotel_id,
            "arrival": arrival,
            "booked_at": arrival - pd.to_timedelta(lead, unit="D"),
            "lead_time": lead,
            "nights": nights,
            "adults": source.adults,
            "children": source.children.fillna(0).astype("int64"),
            "month": arrival.dt.month,
            "canceled": source.is_canceled.astype("int64"),
            "observed_rate": source.adr,
            "label_available_at": pd.concat(
                [
                    arrival + pd.to_timedelta(nights, unit="D"),
                    pd.to_datetime(source.reservation_status_date, errors="raise"),
                ],
                axis=1,
            ).max(axis=1),
        }
    )


def prepare(
    source: Path,
    output: Path,
    settings: Settings,
    limit: int | None = None,
    *,
    arrival_start: date | None = None,
    arrival_end: date | None = None,
) -> None:
    raw = pd.read_csv(source)
    full = normalize(raw, settings)
    if arrival_start and arrival_end and arrival_start > arrival_end:
        raise ValueError("Backfill start must precede end")
    frame = full
    if arrival_start:
        frame = frame[frame.arrival >= pd.Timestamp(arrival_start)]
    if arrival_end:
        frame = frame[frame.arrival <= pd.Timestamp(arrival_end)]
    if limit is not None:
        frame = frame.iloc[:limit]
    if frame.empty or not frame.booking_id.is_unique:
        raise ValueError("Empty batch or duplicate booking keys")
    output.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(output / "bookings.parquet", index=False, coerce_timestamps="us")
    pd.DataFrame(
        [
            {
                "hotel_id": hotel_id,
                "capacity": int(settings.conference["capacity"]),
                "currency": settings.default_currency,
                "commission": float(settings.conference["commission"]),
                "synthetic": True,
            }
            for hotel_id in settings.hotels.values()
        ]
    ).to_parquet(output / "inventory.parquet", index=False)
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    receipt = {
        "source": "https://www.kaggle.com/datasets/jessemostipak/hotel-booking-demand",
        "license": "CC BY 4.0",
        "sha256": digest,
        "raw_rows": len(raw),
        "columns": len(raw.columns),
        "export_rows": len(frame),
        "missing_children": int(raw.children.isna().sum()),
        "source_duplicate_rows_preserved": int(raw.duplicated().sum()),
        "arrival_min": str(full.arrival.min().date()),
        "arrival_max": str(full.arrival.max().date()),
    }
    (output / "source_receipt.json").write_text(
        json.dumps(receipt, indent=2), encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path, default=Path("data/raw/hotel_bookings.csv")
    )
    parser.add_argument("--output", type=Path, default=Path("data/local"))
    parser.add_argument("--limit", type=int)
    parser.add_argument("--arrival-start", type=date.fromisoformat)
    parser.add_argument("--arrival-end", type=date.fromisoformat)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("limit must be positive")
    prepare(
        args.source,
        args.output,
        load_settings(),
        args.limit,
        arrival_start=args.arrival_start,
        arrival_end=args.arrival_end,
    )


if __name__ == "__main__":
    main()
