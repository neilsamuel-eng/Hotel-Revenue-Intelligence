#!/usr/bin/env bash
set -euo pipefail
runtime=/tmp/hotel-revenue-runtime
export PATH="$runtime/py/bin:$PATH"
export JAVA_HOME="$runtime/jre/usr/lib/jvm/java-17-openjdk-amd64"
export SPARK_LOCAL_IP=127.0.0.1
export SPARK_LOCAL_HOSTNAME=localhost
cd "$(dirname "$0")/.."
export HOTEL_DELTA_JARS="$PWD/data/local/jars"
export DBT_LOG_PATH="$PWD/data/local/dbt-linux-logs"
export DBT_TARGET_PATH="$PWD/data/local/dbt-linux-target"
java="$JAVA_HOME/bin/java"
"$java" -version
if [[ ${1:-} != --dag-only ]]; then
for count in 500 520 520; do
  python -m hotel_studio.delta_batch --limit "$count"
  python - "$count" <<'PY'
from pathlib import Path
import json,sys
receipt=json.loads(Path("data/local/delta_receipt.json").read_bytes())
assert receipt["batch_rows"] == receipt["silver_rows"] == int(sys.argv[1]), receipt
with Path("docs/evidence/delta-reconciliation.jsonl").open("a") as stream:
    stream.write(json.dumps(receipt)+"\n")
PY
done
fi
export HOTEL_DUCKDB="$PWD/data/local/hotel-airflow.duckdb"
export AIRFLOW_HOME="$runtime/airflow"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/orchestration"
airflow db migrate
airflow dags test booking_warehouse 2025-01-01 --conf '{"row_limit":520,"arrival_start":"2015-07-01","arrival_end":"2017-08-31"}'
