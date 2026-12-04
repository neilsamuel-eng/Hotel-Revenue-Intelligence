"""Persist a checksum-addressed policy corpus through a caller-owned connection."""

from collections.abc import Iterable
from typing import Any

from .knowledge import Embed
from .policies import PolicyDocument


def write_corpus(
    connection: Any,
    docs: Iterable[PolicyDocument],
    embed: Embed,
    *,
    tenant: str,
    corpus: str,
) -> int:
    cached: dict[str, list[float]] = {}
    rows = []
    for doc in docs:
        text = " ".join((*doc.aliases, doc.section, doc.text))
        if text not in cached:
            cached[text] = embed(text)
        rows.append(
            (
                tenant,
                corpus,
                doc.document_id,
                doc.hotel_id,
                doc.effective,
                doc.policy_id,
                doc.section,
                list(doc.aliases),
                doc.source,
                doc.text,
                doc.parent_context,
                str(cached[text]),
            )
        )
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute("SELECT set_config('studio.tenant_id', %s, true)", (tenant,))
        cursor.executemany(
            """INSERT INTO policy_passages
            (tenant_id, corpus, document_id, hotel_id, effective, policy_id, section, aliases, source, passage, parent_context, embedding)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector)
            ON CONFLICT (tenant_id,corpus,document_id) DO NOTHING""",
            rows,
        )
    return len(rows)
