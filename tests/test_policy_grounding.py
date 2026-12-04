"""Development-only policy cases kept apart from the frozen evaluation."""

from datetime import date

from hotel_studio.knowledge import LocalEmbedding, MemoryPolicyIndex, PolicySearch
from hotel_studio.policies import PolicyDocument, docling_parse
from hotel_studio.policy_chunks import extract_chunks


def test_docling_children_keep_table_qualifiers_and_require_requested_evidence(
    tmp_path,
):
    source = tmp_path / "guest-terms.html"
    source.write_text(
        """<html><body><h1>Guest terms</h1>
        <h2>Cancellation</h2><p>Flexible rates may be cancelled 48 hours before arrival.</p>
        <p>The first night is charged after the deadline.</p>
        <h2>Breakfast</h2><h3>Breakfast rates</h3>
        <table><thead><tr><th>Guest group</th><th>Breakfast charge EUR</th><th>Qualification</th></tr></thead>
        <tbody><tr><td>Children</td><td>8</td><td>Only ages 6 to 11 with a registered adult</td></tr>
        <tr><td>Adults</td><td>15</td><td>Includes all adults staying overnight</td></tr></tbody>
        </table></body></html>""",
        encoding="utf-8",
    )
    parts = list(extract_chunks(docling_parse(source), fallback_section="Guest terms"))
    assert len(parts) == 4
    table = [part for part in parts if "Guest group" in part.text]
    assert len(table) == 2
    assert table[0].parent_context == table[1].parent_context
    assert all(
        "Adults" in part.parent_context and "Children" in part.parent_context
        for part in table
    )
    assert "Breakfast rates" in table[0].section
    effective = date(2017, 1, 1)
    documents = [
        PolicyDocument(
            f"development-source:{idx}",
            "city",
            effective,
            "guest_terms",
            part.section,
            (),
            source.name,
            part.text,
            part.parent_context,
        )
        for idx, part in enumerate(parts)
    ]
    search = PolicySearch(MemoryPolicyIndex(documents, LocalEmbedding(64)))
    answer = search.search(
        "city", effective, "What is the breakfast charge for children?"
    )
    assert len(answer.evidence) == 1
    cite = answer.evidence[0]
    assert cite.source == source.name
    assert "Breakfast charge EUR" in cite.quote and "Only ages 6 to 11" in cite.quote
    assert "Adults" not in cite.quote
    assert search.search(
        "city",
        effective,
        "What is the cancellation refund credit-card processing time?",
    ).abstained
    assert search.search(
        "resort", effective, "What is the breakfast charge for children?"
    ).abstained
    assert search.search(
        "city", date(2016, 12, 31), "What is the breakfast charge for children?"
    ).abstained
