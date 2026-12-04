"""Transactional booking replay with a broker-independent checkpoint store."""

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class BookingEvent:
    booking_id: str
    version: int
    event_time: datetime
    status: str

    @property
    def event_id(self) -> str:
        return hashlib.sha256(f"{self.booking_id}:{self.version}".encode()).hexdigest()

    @classmethod
    def parse(cls, payload: str) -> "BookingEvent":
        row = json.loads(payload)
        if not isinstance(row, dict) or set(row) != {
            "booking_id",
            "version",
            "event_time",
            "status",
            "event_id",
        }:
            raise ValueError("invalid event schema")
        event = cls(
            row["booking_id"],
            row["version"],
            datetime.fromisoformat(row["event_time"]),
            row["status"],
        )
        if (
            not isinstance(event.booking_id, str)
            or not event.booking_id
            or len(event.booking_id) > 80
            or type(event.version) is not int
            or event.version < 1
            or event.event_time.tzinfo is None
            or event.status not in ("reserved", "canceled", "arrived")
            or row["event_id"] != event.event_id
        ):
            raise ValueError("invalid event attributes")
        return event

    def payload(self) -> str:
        return json.dumps(
            {
                "booking_id": self.booking_id,
                "version": self.version,
                "event_time": self.event_time.isoformat(),
                "status": self.status,
                "event_id": self.event_id,
            },
            sort_keys=True,
        )


class ReplayStore:
    def __init__(self, connection: sqlite3.Connection, *, allowed_lateness: timedelta):
        if allowed_lateness <= timedelta(0):
            raise ValueError("positive watermark delay required")
        self.connection = connection
        self.allowed_lateness = allowed_lateness
        self.connection.executescript("""
        CREATE TABLE IF NOT EXISTS watermark (id INTEGER PRIMARY KEY CHECK (id = 1), cutoff TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS seen (id TEXT PRIMARY KEY, digest TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS bookings (id TEXT PRIMARY KEY, version INTEGER, status TEXT, time TEXT);
        CREATE TABLE IF NOT EXISTS checkpoints (topic TEXT, part INTEGER, offset INTEGER,
          PRIMARY KEY(topic, part));
        CREATE TABLE IF NOT EXISTS dead_letters (topic TEXT, part INTEGER, offset INTEGER,
          reason TEXT, PRIMARY KEY(topic, part, offset));
        """)

        # A legacy checkpoint can only recover the maximum still in its booking rows.
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            if self._watermark() is None:
                latest = self.connection.execute(
                    "SELECT max(time) FROM bookings"
                ).fetchone()[0]
                if latest:
                    self._advance_watermark(datetime.fromisoformat(latest))

    def _watermark(self) -> datetime | None:
        row = self.connection.execute(
            "SELECT cutoff FROM watermark WHERE id=1"
        ).fetchone()
        return datetime.fromisoformat(row[0]) if row else None

    def _advance_watermark(self, event_time: datetime) -> None:
        cutoff = (
            event_time.astimezone(timezone.utc) - self.allowed_lateness
        ).isoformat(timespec="microseconds")
        self.connection.execute(
            """INSERT INTO watermark VALUES (1, ?)
            ON CONFLICT(id) DO UPDATE SET cutoff=excluded.cutoff
            WHERE excluded.cutoff > watermark.cutoff""",
            (cutoff,),
        )

    def record(self, topic: str, partition: int, offset: int, payload: str) -> str:
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            previous = self.connection.execute(
                "SELECT offset FROM checkpoints WHERE topic=? AND part=?",
                (topic, partition),
            ).fetchone()
            if previous and offset <= previous[0]:
                return "replayed_offset"
            try:
                if len(payload) > 8192:
                    raise ValueError("payload too large")
                event = BookingEvent.parse(payload)
                result = self._apply(event)
            except (TypeError, ValueError, KeyError, AttributeError):
                result = "invalid"
            if result in {"invalid", "late", "conflict"}:
                self.connection.execute(
                    "INSERT INTO dead_letters VALUES (?,?,?,?)",
                    (topic, partition, offset, result),
                )
            self.connection.execute(
                "INSERT INTO checkpoints VALUES (?,?,?) ON CONFLICT(topic,part) DO UPDATE SET offset=excluded.offset",
                (topic, partition, offset),
            )
        return result

    def _apply(self, event: BookingEvent) -> str:
        stamp = event.event_time.astimezone(timezone.utc).isoformat()
        digest = hashlib.sha256(event.payload().encode()).hexdigest()
        previous = self.connection.execute(
            "SELECT digest FROM seen WHERE id=?", (event.event_id,)
        ).fetchone()
        if previous:
            return "duplicate" if previous[0] == digest else "conflict"
        current = self.connection.execute(
            "SELECT version FROM bookings WHERE id=?", (event.booking_id,)
        ).fetchone()
        if current and current[0] >= event.version:
            return "stale"
        watermark = self._watermark()
        if watermark is not None and event.event_time < watermark:
            return "late"
        self._advance_watermark(event.event_time)
        self.connection.execute(
            "INSERT INTO seen VALUES (?,?)", (event.event_id, digest)
        )
        self.connection.execute(
            "INSERT INTO bookings VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,status=excluded.status,time=excluded.time",
            (event.booking_id, event.version, event.status, stamp),
        )
        return "applied"
