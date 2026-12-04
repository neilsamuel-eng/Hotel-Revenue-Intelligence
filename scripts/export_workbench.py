"""Publish an aggregate-only snapshot from verified warehouse and evaluation artifacts."""

import json
from pathlib import Path

import duckdb

from hotel_studio.settings import load_settings

EVIDENCE = Path("docs/evidence")
OUTPUT = Path("ui/data/workbench.json")


def rows(connection, sql: str) -> list[dict]:
    cursor = connection.execute(sql)
    columns = [field[0] for field in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def export() -> None:
    settings = load_settings()
    with duckdb.connect("data/local/hotel.duckdb", read_only=True) as connection:
        daily = rows(
            connection,
            """
            SELECT hotel_id, CAST(stay_date AS VARCHAR) AS day, occupied_room_nights AS nights,
                   gross_revenue AS gross, modeled_net_room_revenue AS net, capacity
            FROM "hotel".hotel.hotel_stay_metrics WHERE stay_date BETWEEN '2017-03-01' AND '2017-08-31'
            ORDER BY stay_date
        """,
        )
        risk = rows(
            connection,
            """
            SELECT hotel_id, strftime(arrival, '%Y-%m') AS month,
                   CASE WHEN lead_time < 7 THEN '0–6 days' WHEN lead_time < 30 THEN '7–29 days'
                        WHEN lead_time < 90 THEN '30–89 days' ELSE '90+ days' END AS band,
                   COUNT(*) AS bookings, SUM(canceled) AS canceled
            FROM "hotel".hotel.fct_bookings WHERE arrival BETWEEN '2017-03-01' AND '2017-08-31'
            GROUP BY ALL ORDER BY month, band
        """,
        )
        pace = rows(
            connection,
            """
            SELECT hotel_id, strftime(arrival, '%Y-%m') AS month,
                   SUM(bookings) AS bookings,
                   SUM(CASE WHEN date_diff('day', booked_at, arrival) >= 30 THEN bookings ELSE 0 END) AS advance
            FROM "hotel".hotel.booking_pace WHERE arrival BETWEEN '2017-03-01' AND '2017-08-31'
            GROUP BY ALL ORDER BY month
        """,
        )
    models = json.loads((EVIDENCE / "model-metrics.json").read_bytes())
    data = {
        "hotels": [
            {"id": value, "name": name} for name, value in settings.hotels.items()
        ],
        "daily": daily,
        "risk": risk,
        "pace": pace,
        "forecast": models["forecast"],
        "cancellation_model": models["cancellation"]["calibrated_lightgbm"],
        "conference": json.loads(
            (EVIDENCE / "conference-simulation.json").read_bytes()
        ),
        "constraints": {
            key: settings.conference[key]
            for key in (
                "capacity",
                "reference_rate",
                "min_rate",
                "max_rate",
                "commission",
                "elasticity",
                "relocation_cost",
                "max_extra_inventory",
                "max_displacement_probability",
                "competitor_rate",
            )
        },
        "conference_hotel": settings.conference_hotel_id,
        "replay": json.loads((EVIDENCE / "conference-replay.json").read_bytes()),
        "evaluation": json.loads(
            (EVIDENCE / "investigation-acceptance.json").read_bytes()
        ),
    }
    OUTPUT.write_text(
        json.dumps(data, separators=(",", ":"), default=str), encoding="utf-8"
    )
    print(
        f"Exported {len(daily)} daily aggregates, {len(risk)} risk cohorts and {len(pace)} pace cohorts."
    )


if __name__ == "__main__":
    export()
