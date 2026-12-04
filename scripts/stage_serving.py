"""Stage existing verified artifacts for a portable read-only serving mount."""

import hashlib
import json
import shutil
from dataclasses import asdict
from pathlib import Path

from hotel_studio.model_registry import LocalModelRegistry
from docling.backend.html_backend import HTMLDocumentBackend
from docling.datamodel.base_models import InputFormat
from docling.datamodel.document import InputDocument

from hotel_studio.policies import generate
from hotel_studio.settings import load_settings

ROOT = Path("data/local")
TARGET = ROOT / "serving"


def parse_html(path: Path) -> str:
    """Run Docling's declarative HTML backend without initializing PDF pipelines."""
    if path.suffix != ".html" or path.stat().st_size > 250_000:
        raise ValueError("The portable corpus only accepts bounded HTML policies")
    document = InputDocument(path, format=InputFormat.HTML, backend=HTMLDocumentBackend)
    if not document.valid:
        raise ValueError(f"Docling could not parse {path.name}")
    return document._backend.convert().export_to_markdown()


def main() -> None:
    selected = json.loads((ROOT / "models/registry.json").read_bytes())
    registry = LocalModelRegistry(ROOT / "models/registry")
    version = registry.client.get_model_version(
        selected["name"], selected["model_version"]
    )
    model = Path(
        registry.client.download_artifacts(version.run_id, version.tags["artifact"])
    )
    if hashlib.sha256(model.read_bytes()).hexdigest() != version.tags["sha256"]:
        raise ValueError("Registered model checksum mismatch")
    metrics = Path(registry.client.download_artifacts(version.run_id, "metrics.json"))
    for source, relative in (
        (model, "local/models/decision-models.joblib"),
        (metrics, "local/models/metrics.json"),
        (ROOT / "hotel.duckdb", "local/hotel.duckdb"),
        (Path("data/raw/hotel_bookings.csv"), "raw/hotel_bookings.csv"),
    ):
        target = TARGET / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    shutil.copytree(ROOT / "reranker", TARGET / "local/reranker", dirs_exist_ok=True)
    chunks = generate(TARGET / "local/policies", load_settings(), parse_html)
    corpus = json.dumps([asdict(chunk) for chunk in chunks], default=str).encode(
        "utf-8"
    )
    (TARGET / "local/models/policy-corpus.json").write_bytes(corpus)

    manifest = {
        "name": version.name,
        "policy_sha256": hashlib.sha256(corpus).hexdigest(),
        "model_version": str(version.version),
        "sha256": version.tags["sha256"],
        "metrics_sha256": hashlib.sha256(metrics.read_bytes()).hexdigest(),
    }
    (TARGET / "local/models/serving.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(f"Staged immutable registered artifact {version.name}/{version.version}.")


if __name__ == "__main__":
    main()
