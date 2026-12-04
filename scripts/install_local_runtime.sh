#!/usr/bin/env bash
set -euo pipefail
root=/tmp/hotel-revenue-runtime
mkdir -p "$root"
cd "$root"
if [[ ! -d jre/usr/lib/jvm ]]; then
  apt-get download openjdk-17-jre-headless
  for archive in openjdk-17-jre-headless*.deb; do dpkg-deb -x "$archive" jre; done
  while IFS= read -r -d '' symlink; do
    target=$(readlink "$symlink")
    if [[ "$target" == /etc/* && -e "jre$target" ]]; then
      ln -sfn "$root/jre$target" "$symlink"
    fi
  done < <(find jre/usr/lib/jvm -type l -print0)
fi
if [[ ! -x py/bin/python ]]; then python3 -m venv py; fi
py/bin/pip -q install pyspark==3.5.5 delta-spark==3.3.0 pandas==2.2.3 pyarrow==19.0.1 dbt-duckdb==1.9.3 apache-airflow==2.10.5
