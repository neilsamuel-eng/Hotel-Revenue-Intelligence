"""Generate and parse bounded, explicitly fictional policy documents."""

import hashlib
import html
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .policy_chunks import extract_chunks
from .settings import Settings


@dataclass(frozen=True)
class PolicyDocument:
    document_id: str
    hotel_id: str
    effective: date
    policy_id: str
    section: str
    aliases: tuple[str, ...]
    source: str
    text: str
    parent_context: str = ""

    @property
    def source_version(self) -> str:
        return self.document_id.split(":", 1)[0]


def docling_parse(path: Path) -> str:
    from docling.document_converter import DocumentConverter

    if (
        path.suffix.lower() not in {".html", ".docx", ".pdf"}
        or path.stat().st_size > 250_000
    ):
        raise ValueError("Unsupported policy document format or size")
    return DocumentConverter().convert(str(path)).document.export_to_markdown()


def generate(
    directory: Path,
    settings: Settings,
    parse: Callable[[Path], str],
    definitions: Path = Path("config/policies.json"),
) -> list[PolicyDocument]:
    directory.mkdir(parents=True, exist_ok=True)
    rows = json.loads(definitions.read_text(encoding="utf-8"))
    output = []
    scenario = settings.conference
    terms = {
        "cancellation_hours": settings.flexible_cancellation_hours,
        "commission_percent": f"{float(scenario['commission']) * 100:g}",
        "currency": settings.default_currency,
        "relocation": scenario["relocation_cost"],
        "min_rate": scenario["min_rate"],
        "max_rate": scenario["max_rate"],
        "capacity": scenario["capacity"],
        "extra_inventory": scenario["max_extra_inventory"],
        "displacement_percent": f"{float(scenario['max_displacement_probability']) * 100:g}",
    }
    for hotel_id in settings.hotels.values():
        if not hotel_id.isidentifier():
            raise ValueError("Untrusted hotel identifier")
        for rule in rows:
            policy_id = rule["id"]
            clause = rule["text"].format_map(terms)
            if not policy_id.isidentifier():
                raise ValueError("Untrusted policy identifier")
            path = directory / f"{hotel_id}-{policy_id}.html"
            table = ""
            if policy_id == "inventory":
                table = (
                    "<table><thead><tr><th>Capacity</th><th>Extra booking limit</th></tr></thead>"
                    f"<tbody><tr><td>{int(scenario['capacity'])}</td>"
                    f"<td>{int(scenario['max_extra_inventory'])}</td></tr></tbody></table>"
                )
            body = (
                f"<html><body><h1>Synthetic test policy</h1><h2>{html.escape(rule['section'])}</h2>"
                f"<p>{html.escape(clause)}</p>{table}</body></html>"
            )
            path.write_text(body, encoding="utf-8")
            text = parse(path)
            if not text.strip() or len(text) > settings.knowledge["max_characters"]:
                raise ValueError("Policy parser returned an invalid document")
            if table and not all(
                item in text for item in ("Capacity", "Extra booking limit")
            ):
                raise ValueError("Parsed inventory policy lost its table headers")
            if clause not in text:
                raise ValueError("Parsed document lost the canonical policy clause")
            digest = hashlib.sha256(body.encode()).hexdigest()[:16]
            chunks = list(extract_chunks(text, fallback_section=rule["section"]))
            if not chunks:
                raise ValueError(f"Parsed policy has no evidence: {path.name}")
            for position, chunk in enumerate(chunks):
                output.append(
                    PolicyDocument(
                        f"{digest}-{hotel_id}:{position}",
                        hotel_id,
                        date(2015, 7, 1),
                        policy_id,
                        chunk.section,
                        tuple(rule["aliases"]),
                        path.name,
                        chunk.text,
                        chunk.parent_context,
                    )
                )
    return output
