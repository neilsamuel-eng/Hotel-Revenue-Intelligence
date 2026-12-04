"""Backfillable booking pipeline orchestration."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from airflow import DAG
from airflow.models.param import Param
from airflow.operators.bash import BashOperator

PROJECT_ROOT = str(Path(__file__).resolve().parents[1])

with DAG(
    dag_id="booking_warehouse",
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=30)},
    params={
        "row_limit": Param(500, type="integer", minimum=1, maximum=119390),
        "arrival_start": Param("2015-07-01", type="string", format="date"),
        "arrival_end": Param("2017-08-31", type="string", format="date"),
    },
) as dag:
    prepare = BashOperator(
        task_id="prepare_bookings",
        cwd=PROJECT_ROOT,
        bash_command='python -m hotel_studio.bookings --arrival-start "$ARRIVAL_START" --arrival-end "$ARRIVAL_END"',
        env={
            "ARRIVAL_START": "{{ params.arrival_start }}",
            "ARRIVAL_END": "{{ params.arrival_end }}",
        },
        append_env=True,
    )
    merge = BashOperator(
        task_id="merge_booking_delta",
        cwd=PROJECT_ROOT,
        bash_command='python -m hotel_studio.delta_batch --limit "$ROW_LIMIT"',
        env={"ROW_LIMIT": "{{ params.row_limit }}"},
        append_env=True,
    )
    quality = BashOperator(
        task_id="build_and_check_warehouse",
        cwd=PROJECT_ROOT,
        bash_command="dbt build --project-dir warehouse --profiles-dir warehouse --target local",
        env={"HOTEL_BOOKINGS_INPUT": "silver_bookings/*.parquet"},
        append_env=True,
    )
    prepare >> merge >> quality
