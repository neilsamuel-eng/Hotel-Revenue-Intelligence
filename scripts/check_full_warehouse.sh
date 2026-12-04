#!/usr/bin/env bash
set -euo pipefail
runtime=/tmp/hotel-revenue-runtime
export PATH="$runtime/py/bin:$PATH"
export JAVA_HOME="$runtime/jre/usr/lib/jvm/java-17-openjdk-amd64"
export SPARK_LOCAL_IP=127.0.0.1 SPARK_LOCAL_HOSTNAME=localhost
cd "$(dirname "$0")/.."
export HOTEL_DELTA_JARS="$PWD/data/local/jars"
export HOTEL_DUCKDB="$PWD/data/local/hotel.duckdb"
export HOTEL_BOOKINGS_INPUT="silver_bookings/*.parquet"
export DBT_LOG_PATH="$PWD/data/local/dbt-full-logs" DBT_TARGET_PATH="$PWD/data/local/dbt-full-target"
python -m hotel_studio.delta_batch
python - <<'PY'
import json
from pathlib import Path
receipt = Path("data/local/delta_receipt.json").read_bytes()
result = json.loads(receipt)
assert result["batch_rows"] == result["silver_rows"] == 119390, result
Path("docs/evidence/delta-full.json").write_bytes(receipt)
PY
dbt build --project-dir warehouse --profiles-dir warehouse --target local
cp "$DBT_TARGET_PATH/run_results.json" docs/evidence/dbt-run-results.json
dbt docs generate --project-dir warehouse --profiles-dir warehouse --target local --no-write-json
python - <<'PY'
import json
from pathlib import Path
manifest = json.loads(Path("data/local/dbt-full-target/manifest.json").read_bytes())
lineage = {key: node["depends_on"]["nodes"] for key, node in manifest["nodes"].items()}
Path("docs/evidence/dbt-lineage.json").write_text(json.dumps(lineage, indent=2), encoding="utf-8")
PY