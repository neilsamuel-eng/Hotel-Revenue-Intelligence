"""Bounded BigQuery validation for the approved, isolated managed project."""

import argparse
import json
import re

import google.auth
from google.cloud import bigquery

SOURCES = {"bookings": 119390, "inventory": 2}


def run(project: str, region: str) -> None:
    if not re.fullmatch(r"hotel-revenue-[a-z0-9-]{2,15}", project):
        raise PermissionError("Expected the dedicated hotel project")
    credentials, actual = google.auth.default()
    if actual != project:
        raise PermissionError("Managed workload ADC project mismatch")
    client = bigquery.Client(project=project, location=region, credentials=credentials)
    dataset = f"{project}.hotel_analytics"
    reported = {}
    for relation, expected in SOURCES.items():
        destination = f"{dataset}.{relation}"
        config = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.PARQUET,
            write_disposition=bigquery.WriteDisposition.WRITE_EMPTY,
        )
        try:
            actual_rows = client.get_table(destination).num_rows
        except Exception as error:
            if getattr(error, "code", None) != 404:
                raise
            job = client.load_table_from_uri(
                f"gs://{project}-artifacts/warehouse/{relation}.parquet",
                destination,
                job_config=config,
            )
            job.result(timeout=90)
            actual_rows = client.get_table(destination).num_rows
        if actual_rows != expected:
            raise ValueError(
                f"Managed {relation} count differs from the verified source"
            )
        reported[relation] = actual_rows
    job = client.query(
        f"SELECT COUNT(*) AS row_count FROM `{dataset}.bookings`",
        job_config=bigquery.QueryJobConfig(maximum_bytes_billed=32 * 1024 * 1024),
    )
    if next(iter(job.result(timeout=60))).row_count != SOURCES["bookings"]:
        raise ValueError("Managed query reconciliation failed")
    print(
        json.dumps(
            {
                "project": project,
                "rows": reported,
                "query_bytes_billed": job.total_bytes_billed,
            }
        )
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--project", required=True)
    cli.add_argument("--region", default="us-central1")
    cli.add_argument(
        "--confirm-approved-managed-validation", required=True, action="store_true"
    )
    args = cli.parse_args()
    run(args.project, args.region)


if __name__ == "__main__":
    main()
