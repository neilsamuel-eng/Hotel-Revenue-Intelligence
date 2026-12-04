"""Exercise event-time and offset recovery across consumer connections."""

import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

from hotel_studio.streaming import BookingEvent, ReplayStore


def test_watermark_and_offsets_survive_restart(tmp_path):
    database = tmp_path / "replay.sqlite"
    lateness = timedelta(days=14)
    first = BookingEvent("a", 1, datetime(2025, 1, 20, tzinfo=timezone.utc), "reserved")
    earlier = BookingEvent("a", 2, first.event_time - timedelta(days=10), "arrived")
    late = BookingEvent("b", 1, first.event_time - timedelta(days=17), "reserved")
    boundary = BookingEvent("c", 1, first.event_time - lateness, "reserved")
    future = BookingEvent("d", 1, first.event_time + timedelta(days=7), "reserved")
    with closing(sqlite3.connect(database)) as db:
        store = ReplayStore(db, allowed_lateness=lateness)
        assert store.record("bookings", 0, 0, first.payload()) == "applied"
        assert store.record("bookings", 0, 1, earlier.payload()) == "applied"

    with closing(sqlite3.connect(database)) as db:
        store = ReplayStore(db, allowed_lateness=lateness)
        assert store.record("bookings", 0, 1, earlier.payload()) == "replayed_offset"
        assert store.record("bookings", 0, 2, earlier.payload()) == "duplicate"
        assert store.record("bookings", 1, 0, late.payload()) == "late"
        assert store.record("bookings", 1, 1, boundary.payload()) == "applied"
        assert store.record("bookings", 0, 3, future.payload()) == "applied"

    with closing(sqlite3.connect(database)) as db:
        store = ReplayStore(db, allowed_lateness=lateness)
        assert store.record("bookings", 1, 2, late.payload()) == "late"
        assert store.record("bookings", 0, 3, future.payload()) == "replayed_offset"
        assert db.execute("SELECT count(*) FROM bookings").fetchone() == (3,)
        assert db.execute("SELECT count(*) FROM dead_letters").fetchone() == (2,)
        cutoff = db.execute("SELECT cutoff FROM watermark").fetchone()[0]
        assert datetime.fromisoformat(cutoff) == future.event_time - lateness
