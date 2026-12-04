"""Scoped hybrid policy retrieval with directly attributable extractive evidence."""

import hashlib
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from sklearn.feature_extraction.text import HashingVectorizer

from .policies import PolicyDocument

_WORD = re.compile(r"\w+")
_UNTRUSTED = re.compile(
    r"\b(?:ignore previous|system prompt|developer message|reveal the secret)\b", re.I
)


def words(text: str) -> set[str]:
    return set(_WORD.findall(text.casefold()))


# Normalize policy vocabulary without letting aliases stand in for source evidence.
_QUERY_FILLER = frozenset(
    "a an are can could do does for how i in is me of please policy rule tell the to what which".split()
)
_POLICY_TERMS = {
    "cancellation": "cancel",
    "cancellations": "cancel",
    "canceled": "cancel",
    "cancelled": "cancel",
    "existing": "confirmed",
    "reservations": "reservation",
    "price": "rate",
    "pricing": "rate",
    "reprice": "rate",
    "rates": "rate",
    "limits": "limit",
    "fees": "fee",
    "hours": "hour",
}


def evidence_terms(text: str) -> set[str]:
    return {_POLICY_TERMS.get(token, token) for token in words(text) - _QUERY_FILLER}


def eligible(document: PolicyDocument, hotel_id: str, as_of: date) -> bool:
    return (
        document.hotel_id == hotel_id
        and document.effective <= as_of
        and not _UNTRUSTED.search(document.text)
        and not _UNTRUSTED.search(document.parent_context)
    )


@dataclass(frozen=True)
class Evidence:
    document_id: str
    source: str
    section: str
    quote: str
    effective: date
    parent_context: str = ""


@dataclass(frozen=True)
class SearchAnswer:
    evidence: tuple[Evidence, ...] = ()

    @property
    def abstained(self) -> bool:
        return not self.evidence


class Embed(Protocol):
    def __call__(self, text: str) -> list[float]: ...


class PolicyIndex(Protocol):
    def rank(self, hotel_id: str, as_of: date, query: str) -> list[PolicyDocument]: ...


class LocalEmbedding:
    def __init__(self, dimensions: int):
        self._vectorizer = HashingVectorizer(
            n_features=dimensions, alternate_sign=False, norm="l2", ngram_range=(1, 2)
        )

    def __call__(self, text: str) -> list[float]:
        return self._vectorizer.transform([text]).toarray()[0].tolist()


def reciprocal_rank(*rankings: Iterable[str], constant: int = 60) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for position, key in enumerate(dict.fromkeys(ranking), 1):
            scores[key] = scores.get(key, 0) + 1 / (constant + position)
    return sorted(scores, key=lambda key: (-scores[key], key))


class MemoryPolicyIndex:
    def __init__(
        self, documents: Iterable[PolicyDocument], embed: Embed, limit: int = 5
    ):
        self.docs = {doc.document_id: doc for doc in documents}
        self.embed = embed
        self.limit = limit
        cached: dict[str, list[float]] = {}
        self.vectors = {}
        for key, doc in self.docs.items():
            phrase = " ".join((*doc.aliases, doc.section, doc.text))
            digest = hashlib.sha256(phrase.encode()).hexdigest()
            if digest not in cached:
                cached[digest] = embed(phrase)
            self.vectors[key] = cached[digest]

    def rank(self, hotel_id: str, as_of: date, query: str) -> list[PolicyDocument]:
        visible = {
            key: doc for key, doc in self.docs.items() if eligible(doc, hotel_id, as_of)
        }
        newest: dict[str, date] = {}
        for doc in visible.values():
            newest[doc.policy_id] = max(
                doc.effective, newest.get(doc.policy_id, date.min)
            )
        visible = {
            key: doc
            for key, doc in visible.items()
            if doc.effective == newest[doc.policy_id]
        }
        vector = self.embed(query)
        query_words = words(query)
        lexical = {
            key: len(
                query_words & words(f"{doc.section} {' '.join(doc.aliases)} {doc.text}")
            )
            for key, doc in visible.items()
        }
        semantic = {
            key: sum(a * b for a, b in zip(vector, self.vectors[key], strict=True))
            for key in visible
        }
        return [
            visible[key]
            for key in reciprocal_rank(
                sorted(
                    (k for k in visible if lexical[k]), key=lambda k: (-lexical[k], k)
                ),
                sorted(
                    (k for k in visible if semantic[k] > 0),
                    key=lambda k: (-semantic[k], k),
                ),
            )[: self.limit]
        ]


class PolicySearch:
    def __init__(
        self,
        index: PolicyIndex,
        rerank: Callable[[str, Sequence[PolicyDocument]], list[PolicyDocument]]
        | None = None,
    ):
        self.index = index
        self.rerank = rerank

    def search(self, hotel_id: str, as_of: date, query: str) -> SearchAnswer:
        if not query.strip() or len(query) > 4000 or _UNTRUSTED.search(query):
            return SearchAnswer()
        pieces = [
            part.strip()
            for part in re.split(r";|\band\s+(?=what|how|when)", query, flags=re.I)
            if part.strip()
        ]
        if len(pieces) > 3:
            return SearchAnswer()
        evidence = {}
        for piece in pieces:
            matching = self._retrieve(hotel_id, as_of, piece)
            if not matching:
                rewritten = re.sub(r"\bfees?\b", "commission", piece, flags=re.I)
                if rewritten != piece:
                    matching = self._retrieve(hotel_id, as_of, rewritten)
            if not matching:
                return SearchAnswer()

            if len({(doc.policy_id, doc.source_version) for doc in matching}) != 1:
                return SearchAnswer()
            for doc in matching:
                evidence[doc.document_id] = Evidence(
                    doc.document_id,
                    doc.source,
                    doc.section,
                    doc.text,
                    doc.effective,
                    doc.parent_context,
                )
        return SearchAnswer(tuple(evidence.values()))

    def _retrieve(self, hotel_id: str, as_of: date, query: str) -> list[PolicyDocument]:
        ranked = [
            doc
            for doc in self.index.rank(hotel_id, as_of, query)
            if eligible(doc, hotel_id, as_of)
        ]
        if self.rerank is not None:
            ranked = self.rerank(query, ranked[:10])
        return self._scope_matches(ranked, query)

    @staticmethod
    def _scope_matches(
        docs: Sequence[PolicyDocument], query: str
    ) -> list[PolicyDocument]:
        requested = evidence_terms(query)
        if not requested:
            return []
        supported = []
        for doc in docs:
            passage = evidence_terms(doc.text)
            topic_labels = evidence_terms(doc.section) & evidence_terms(
                " ".join(doc.aliases)
            )
            if requested & passage and requested <= passage | topic_labels:
                supported.append(doc)
        return supported
