"""Merge booking batches into Bronze and Silver Delta tables and export Parquet."""

import argparse
import json
import os
from pathlib import Path

from delta import DeltaTable, configure_spark_with_delta_pip
from pyspark.sql import DataFrame, SparkSession


def merge(spark: SparkSession, incoming: DataFrame, target: Path) -> None:
    address = target.resolve().as_uri()
    if DeltaTable.isDeltaTable(spark, address):
        (
            DeltaTable.forPath(spark, address)
            .alias("current")
            .merge(
                incoming.alias("incoming"),
                "current.booking_id = incoming.booking_id AND current.hotel_id = incoming.hotel_id",
            )
            .whenMatchedUpdateAll(
                "NOT (current.label_available_at <=> incoming.label_available_at) OR current.canceled <> incoming.canceled"
            )
            .whenNotMatchedInsertAll()
            .execute()
        )
    else:
        incoming.write.format("delta").partitionBy("hotel_id").mode(
            "errorifexists"
        ).save(address)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--warehouse", type=Path, default=Path("data/local"))
    cli.add_argument("--limit", type=int)
    args = cli.parse_args()
    base = args.warehouse
    builder = (
        SparkSession.builder.appName("hotel-booking-warehouse")
        .master("local[2]")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog",
            "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        )
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
    )
    jars = os.environ.get("HOTEL_DELTA_JARS")
    if jars:
        directory = Path(jars)
        dependencies = [
            directory / name
            for name in ("delta-spark_2.12-3.3.0.jar", "delta-storage-3.3.0.jar")
        ]
        if not all(file.is_file() for file in dependencies):
            raise ValueError("Expected the two verified local Delta JARs")
        builder = builder.config(
            "spark.jars", ",".join(str(file.resolve()) for file in dependencies)
        )
    else:
        builder = configure_spark_with_delta_pip(builder)
    spark = builder.getOrCreate()
    try:
        source = spark.read.parquet((base / "bookings.parquet").resolve().as_uri())
        if args.limit is not None:
            if args.limit < 1:
                raise ValueError("limit must be positive")
            source = source.orderBy("booking_id").limit(args.limit)
        merge_keys = source.select("hotel_id", "booking_id")
        if merge_keys.distinct().count() != merge_keys.count():
            raise ValueError("Duplicate booking keys")
        bronze, silver = base / "delta/bronze_bookings", base / "delta/silver_bookings"
        merge(spark, source, bronze)
        dimension = spark.read.parquet((base / "inventory.parquet").resolve().as_uri())
        retained = source.join(dimension, "hotel_id", "inner")
        if retained.count() != source.count():
            raise ValueError("Hotel dimension is incomplete")
        merge(spark, retained, silver)
        result = spark.read.format("delta").load(silver.resolve().as_uri())
        result.write.mode("overwrite").parquet(
            (base / "silver_bookings").resolve().as_uri()
        )
        counts = {
            x["hotel_id"]: x["count"]
            for x in result.groupBy("hotel_id").count().collect()
        }
        (base / "delta_receipt.json").write_text(
            json.dumps(
                {
                    "batch_rows": source.count(),
                    "silver_rows": sum(counts.values()),
                    "partitions": counts,
                    "version": DeltaTable.forPath(spark, silver.resolve().as_uri())
                    .history(1)
                    .first()["version"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
