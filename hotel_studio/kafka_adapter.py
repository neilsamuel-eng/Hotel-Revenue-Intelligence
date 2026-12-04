"""Publish and consume bounded simulated booking events over the Kafka protocol."""

import argparse
import sqlite3
from collections import Counter
from datetime import timedelta, timezone
from pathlib import Path

import pandas as pd
from confluent_kafka import Consumer, KafkaException, Producer

from .streaming import BookingEvent, ReplayStore


def produce(bootstrap: str, topic: str, source: Path, limit: int) -> None:
    producer = Producer(
        {
            "bootstrap.servers": bootstrap,
            "enable.idempotence": True,
            "delivery.timeout.ms": 10000,
            "request.timeout.ms": 5000,
        }
    )
    failures: list[str] = []

    def delivered(error, _message) -> None:
        if error:
            failures.append(str(error))

    frame = pd.read_parquet(source).sort_values("booked_at").head(limit)
    events = []
    for row in frame.itertuples(index=False):
        events.extend(
            (
                BookingEvent(
                    row.booking_id,
                    1,
                    row.booked_at.to_pydatetime().replace(tzinfo=timezone.utc),
                    "reserved",
                ),
                BookingEvent(
                    row.booking_id,
                    2,
                    row.arrival.to_pydatetime().replace(tzinfo=timezone.utc),
                    "canceled" if row.canceled else "arrived",
                ),
            )
        )
    for event in sorted(
        events, key=lambda item: (item.event_time, item.booking_id, item.version)
    ):
        producer.produce(
            topic, key=event.booking_id, value=event.payload(), on_delivery=delivered
        )
        producer.poll(0)
    if producer.flush(15) or failures:
        raise RuntimeError("Kafka event delivery failed")


def consume(
    bootstrap: str, topic: str, group: str, path: Path, limit: int
) -> dict[str, int]:
    consumer = Consumer(
        {
            "bootstrap.servers": bootstrap,
            "group.id": group,
            "enable.auto.commit": False,
            "auto.offset.reset": "earliest",
        }
    )
    results: Counter[str] = Counter()
    consumer.subscribe([topic])
    try:
        with sqlite3.connect(path, timeout=10) as db:
            store = ReplayStore(db, allowed_lateness=timedelta(days=14))
            idle = 0
            while sum(results.values()) < limit and idle < 5:
                msg = consumer.poll(2)
                if msg is None:
                    idle += 1
                    continue
                if msg.error():
                    raise KafkaException(msg.error())
                idle = 0
                payload = (msg.value() or b"").decode("utf-8", errors="replace")
                status = store.record(
                    msg.topic(), msg.partition(), msg.offset(), payload
                )
                results[status] += 1
                consumer.commit(message=msg, asynchronous=False)
    finally:
        consumer.close()
    return dict(results)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("produce", "consume"))
    cli.add_argument("--bootstrap", default="localhost:9092")
    cli.add_argument("--topic", default="booking-events")
    cli.add_argument("--group", default="hotel-warehouse")
    cli.add_argument("--source", type=Path, default=Path("data/local/bookings.parquet"))
    cli.add_argument(
        "--checkpoint", type=Path, default=Path("data/local/replay.sqlite")
    )
    cli.add_argument("--limit", type=int, default=20)
    args = cli.parse_args()
    if not 1 <= args.limit <= 1000:
        cli.error("limit must be between 1 and 1000")
    if args.action == "produce":
        produce(args.bootstrap, args.topic, args.source, args.limit)
    else:
        print(
            consume(args.bootstrap, args.topic, args.group, args.checkpoint, args.limit)
        )


if __name__ == "__main__":
    main()
