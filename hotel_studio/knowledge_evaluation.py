"""Evaluate frozen extractive evidence against positive and negative policy scenarios."""

import argparse
import json
from datetime import date
from pathlib import Path

from .knowledge import LocalEmbedding, MemoryPolicyIndex, PolicySearch
from .policies import docling_parse, generate
from .settings import load_settings


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cases", type=Path, default=Path("evals/policy_cases.json"))
    cli.add_argument("--output", type=Path, default=Path("data/local/policies"))
    cli.add_argument("--reranker", type=Path)
    args = cli.parse_args()
    settings = load_settings()
    docs = generate(args.output, settings, docling_parse)
    index = MemoryPolicyIndex(
        docs,
        LocalEmbedding(settings.knowledge["dimensions"]),
        settings.knowledge["top_k"],
    )
    from .reranking import CrossEncoderReranker

    engine = PolicySearch(
        index, CrossEncoderReranker(args.reranker) if args.reranker else None
    )
    catalog = {doc.document_id: doc for doc in docs}
    rows = []
    for case in json.loads(args.cases.read_text(encoding="utf-8")):
        as_of = date.fromisoformat(case["as_of"])
        answer = engine.search(case["hotel_id"], as_of, case["query"])
        expected = set(case["policies"])
        ranked = index.rank(case["hotel_id"], as_of, case["query"])
        recall = expected <= {doc.policy_id for doc in ranked} if expected else None
        actual = {catalog[cite.document_id].policy_id for cite in answer.evidence}
        grounded = all(
            cite.quote == catalog[cite.document_id].text
            and all(line in cite.parent_context for line in cite.quote.splitlines())
            and (args.output / cite.source).is_file()
            for cite in answer.evidence
        )
        rows.append(
            {
                "id": case["id"],
                "recall_at_5": recall,
                "correct": actual == expected,
                "grounded": grounded,
                "citations": len(answer.evidence),
            }
        )
    (args.output / "evaluation.json").write_text(
        json.dumps(
            {
                "documents": len({doc.source for doc in docs}),
                "chunks": len(docs),
                "cases": rows,
                "method": "Exact passage attribution and expected source checks, not semantic generated-answer grading",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    if not all(row["correct"] and row["grounded"] for row in rows):
        raise SystemExit("Frozen policy cases failed")


if __name__ == "__main__":
    main()
