"""Build section-scoped children from Docling's Markdown export."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_TABLE_SEPARATOR = re.compile(r"\|\s*:?-{3,}")


@dataclass(frozen=True)
class PolicyChunk:
    section: str
    text: str
    parent_context: str


def extract_chunks(markdown: str, *, fallback_section: str) -> Iterator[PolicyChunk]:
    headings: list[tuple[int, str]] = []
    lines: list[str] = []
    for line in markdown.splitlines():
        heading = _HEADING.fullmatch(line)
        if heading:
            yield from _section_chunks(headings, lines, fallback_section)
            level, title = len(heading[1]), heading[2]
            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, title))
            lines = []
        else:
            lines.append(line)
    yield from _section_chunks(headings, lines, fallback_section)


def _section_chunks(
    headings: list[tuple[int, str]], lines: list[str], fallback: str
) -> Iterator[PolicyChunk]:
    section = " / ".join(title for _, title in headings) or fallback
    parent = "\n".join([section, *lines]).strip()
    paragraph: list[str] = []
    table: list[str] = []

    def flush() -> Iterator[PolicyChunk]:
        if paragraph:
            yield PolicyChunk(section, "\n".join(paragraph), parent)
            paragraph.clear()
        if table:
            if len(table) < 3 or not _TABLE_SEPARATOR.match(table[1]):
                raise ValueError(
                    f"Parsed policy table lacks headers or rows in {section}"
                )
            for row in table[2:]:
                yield PolicyChunk(section, "\n".join([table[0], table[1], row]), parent)
            table.clear()

    for raw in lines:
        line = raw.strip()
        if not line:
            yield from flush()
        elif line.startswith("|") and line.endswith("|"):
            if paragraph:
                yield from flush()
            table.append(line)
        else:
            if table:
                yield from flush()
            paragraph.append(line)
    yield from flush()
