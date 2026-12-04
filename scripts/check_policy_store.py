"""Verify the local pgvector adapter using a non-owner role."""

import argparse
import json
from datetime import date
from pathlib import Path

import psycopg

from hotel_studio.knowledge import LocalEmbedding, PolicySearch
from hotel_studio.knowledge_postgres import PostgresPolicyIndex
from hotel_studio.policies import docling_parse, generate
from hotel_studio.policy_storage import write_corpus
from hotel_studio.settings import load_settings


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--operator", required=True)
    args = cli.parse_args()
    settings = load_settings()
    root = Path("data/local")
    docs = generate(root / "policies", settings, docling_parse)
    corpus = "synthetic-structured-v1"
    embed = LocalEmbedding(settings.knowledge["dimensions"])
    with psycopg.connect(
        host="127.0.0.1",
        port=5547,
        user=args.operator,
        dbname="postgres",
        password=(root / "postgres-password").read_text().strip(),
        autocommit=True,
        connect_timeout=5,
        client_encoding="UTF8",
    ) as connection:
        connection.execute("""DO $$ BEGIN
            CREATE ROLE hotel_policy_verifier NOLOGIN NOSUPERUSER NOBYPASSRLS;
            EXCEPTION WHEN duplicate_object THEN NULL;
            END $$""")
        connection.execute(
            "GRANT SELECT, INSERT ON policy_passages TO hotel_policy_verifier"
        )
        connection.execute("SET ROLE hotel_policy_verifier")
        write_corpus(connection, docs, embed, tenant="local-a", corpus=corpus)
        write_corpus(connection, docs, embed, tenant="local-a", corpus=corpus)
        first = PolicySearch(
            PostgresPolicyIndex(connection, embed, tenant_id="local-a", corpus=corpus)
        )
        second = PolicySearch(
            PostgresPolicyIndex(connection, embed, tenant_id="local-b", corpus=corpus)
        )
        cases = []
        for case in json.loads(Path("evals/policy_cases.json").read_bytes()):
            scope = date.fromisoformat(case["as_of"])
            verified = first.search(case["hotel_id"], scope, case["query"])
            expected = set(case["policies"])
            ids = {item.document_id for item in verified.evidence}
            observed = {item.policy_id for item in docs if item.document_id in ids}
            assert observed == expected, (case["id"], observed, expected)
            assert second.search(case["hotel_id"], scope, case["query"]).abstained
            cases.append(
                {
                    "id": case["id"],
                    "expected_policy_match": True,
                    "cross_tenant_abstention": True,
                }
            )
        assert first.search(
            "city",
            date(2017, 7, 1),
            "What is the cancellation refund credit-card processing time?",
        ).abstained
        with connection.transaction():
            for tenant, count in (("local-a", len(docs)), ("local-b", 0)):
                connection.execute(
                    "SELECT set_config('studio.tenant_id', %s, true)", (tenant,)
                )
                assert connection.execute(
                    "SELECT count(*) FROM policy_passages WHERE corpus=%s", (corpus,)
                ).fetchone() == (count,)
        indexes = connection.execute("""SELECT indexname FROM pg_indexes
           WHERE tablename='policy_passages' AND indexname IN ('policy_vector','policy_text')""").fetchall()
        assert len(indexes) == 2
    report = {
        "documents": len({item.source for item in docs}),
        "chunks": len(docs),
        "unsupported_refund_abstention": True,
        "idempotent_replay": True,
        "rls_role": "non-owner",
        "cases": cases,
    }
    Path("docs/evidence/postgres-policy-check.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print("PostgreSQL hybrid retrieval, both indexes, row isolation and replay passed.")


if __name__ == "__main__":
    main()
