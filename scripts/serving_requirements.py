"""Print requirements for the serving image without orchestration dependencies."""

import tomllib
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"
EXCLUDED = {
    "dbt-duckdb",
    "dbt-bigquery",
    "delta-spark",
    "pyspark",
    "confluent-kafka",
    "optuna",
    "shap",
}


def main() -> None:
    project = tomllib.loads(PROJECT.read_text(encoding="utf-8"))["project"]
    serving = [
        requirement
        for requirement in project["dependencies"]
        if requirement.split("==", 1)[0] not in EXCLUDED
    ]
    extras = project["optional-dependencies"]
    print("\n".join([*serving, *extras["application"], *extras["documents"]]))


if __name__ == "__main__":
    main()
