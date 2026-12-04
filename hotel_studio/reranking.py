"""Bounded, locally cached cross-encoder for policy passages."""

from collections.abc import Sequence
from pathlib import Path

from .policies import PolicyDocument


class CrossEncoderReranker:
    def __init__(self, model: Path, limit: int = 10):
        if not model.is_dir() or not 1 <= limit <= 20:
            raise ValueError(
                "Pinned local model and a bounded candidate count are required"
            )
        from sentence_transformers import CrossEncoder

        self._model = CrossEncoder(
            str(model), max_length=256, trust_remote_code=False, local_files_only=True
        )
        self._limit = limit

    def __call__(
        self, query: str, policies: Sequence[PolicyDocument]
    ) -> list[PolicyDocument]:
        selected = list(policies[: self._limit])
        if not selected:
            return []
        scores = self._model.predict(
            [(query, (item.parent_context or item.text)[:6000]) for item in selected],
            batch_size=4,
            show_progress_bar=False,
        )
        return [
            item
            for _, item in sorted(
                zip(scores, selected, strict=True),
                key=lambda pair: (-float(pair[0]), pair[1].document_id),
            )
        ]
