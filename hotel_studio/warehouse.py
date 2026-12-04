"""Read-only warehouse contract exposed independently of DuckDB and BigQuery."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class DailyRevenue:
    hotel_id: str
    stay_date: date
    room_nights: int
    gross: float
    net: float
    currency: str


class RevenueWarehouse(Protocol):
    def daily_revenue(
        self, hotel_id: str, start: date, end: date
    ) -> list[DailyRevenue]: ...


class DuckDBRevenueWarehouse:
    def __init__(self, path: Path):
        self.path = path

    def daily_revenue(
        self, hotel_id: str, start: date, end: date
    ) -> list[DailyRevenue]:
        if not hotel_id or start > end or (end - start).days > 366:
            raise ValueError("Requires a bounded hotel/date range")
        import duckdb

        with duckdb.connect(str(self.path), read_only=True) as db:
            catalog = db.execute("SELECT current_database()").fetchone()[0]
            quoted_catalog = catalog.replace('"', '""')
            rows = db.execute(
                f"""
                SELECT hotel_id, stay_date, occupied_room_nights, gross_revenue,
                       modeled_net_room_revenue, currency
                FROM "{quoted_catalog}".hotel.hotel_stay_metrics
                WHERE hotel_id = ? AND stay_date BETWEEN ? AND ?
                ORDER BY stay_date
                """,
                [hotel_id, start, end],
            ).fetchall()
        return [DailyRevenue(*row) for row in rows]
