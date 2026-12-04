"""PostgreSQL hybrid ranking and the guarded personal Vertex adapter."""

import os
import re
from datetime import date
from typing import Any

from .knowledge import Embed, reciprocal_rank
from .policies import PolicyDocument


class PostgresPolicyIndex:
    def __init__(
        self,
        connection: Any,
        embed: Embed,
        *,
        tenant_id: str,
        corpus: str,
        limit: int = 5,
    ):
        if not tenant_id or not corpus or not 1 <= limit <= 20:
            raise ValueError("Tenant, version and bounded ranking required")
        self.connection, self.embed, self.tenant, self.corpus, self.limit = (
            connection,
            embed,
            tenant_id,
            corpus,
            limit,
        )

    def rank(self, hotel_id: str, as_of: date, query: str) -> list[PolicyDocument]:
        vector = str(self.embed(query))
        scope = (self.tenant, self.corpus, hotel_id, as_of)
        with self.connection.transaction(), self.connection.cursor() as cursor:
            cursor.execute("SET LOCAL statement_timeout = '3s'")
            cursor.execute(
                "SELECT set_config('studio.tenant_id', %s, true)", (self.tenant,)
            )
            cursor.execute(
                """SELECT document_id, hotel_id, effective, policy_id, section, aliases, source, passage, parent_context
                FROM policy_passages actual
                WHERE tenant_id=%s AND corpus=%s AND hotel_id=%s AND effective<=%s
                AND NOT EXISTS (
                    SELECT 1 FROM policy_passages newer
                    WHERE newer.tenant_id=actual.tenant_id AND newer.corpus=actual.corpus
                      AND newer.hotel_id=actual.hotel_id AND newer.policy_id=actual.policy_id
                      AND newer.effective > actual.effective AND newer.effective <= %s
                )
                AND search @@ websearch_to_tsquery('english', %s)
                ORDER BY ts_rank_cd(search, websearch_to_tsquery('english', %s)) DESC, document_id LIMIT %s""",
                (*scope, as_of, query, query, self.limit),
            )
            lexical = [PolicyDocument(*row) for row in cursor.fetchall()]
            cursor.execute(
                """SELECT document_id, hotel_id, effective, policy_id, section, aliases, source, passage, parent_context
                FROM policy_passages actual
                WHERE tenant_id=%s AND corpus=%s AND hotel_id=%s AND effective<=%s
                AND NOT EXISTS (
                    SELECT 1 FROM policy_passages newer
                    WHERE newer.tenant_id=actual.tenant_id AND newer.corpus=actual.corpus
                      AND newer.hotel_id=actual.hotel_id AND newer.policy_id=actual.policy_id
                      AND newer.effective > actual.effective AND newer.effective <= %s
                )
                ORDER BY embedding <=> %s::vector LIMIT %s""",
                (*scope, as_of, vector, self.limit),
            )
            semantic = [PolicyDocument(*row) for row in cursor.fetchall()]
        by_id = {doc.document_id: doc for doc in lexical + semantic}
        keys = reciprocal_rank(
            (d.document_id for d in lexical), (d.document_id for d in semantic)
        )
        return [by_id[key] for key in keys[: self.limit]]


class VertexEmbeddings:
    def __init__(self, *, project: str, region: str, model: str, dimensions: int):
        if (
            os.environ.get("HOTEL_PERSONAL_GCP_VERIFIED") != project
            or not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project)
            or not re.fullmatch(r"[a-z]+-[a-z]+[0-9]+", region)
            or model != "gemini-embedding-001"
            or dimensions != 384
        ):
            raise PermissionError("Personal Vertex configuration is not verified")
        import google.auth
        from google.auth.transport.requests import AuthorizedSession

        credentials, actual = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
        if actual != project:
            raise PermissionError("Vertex ADC project mismatch")
        self.url = f"https://{region}-aiplatform.googleapis.com/v1/projects/{project}/locations/{region}/publishers/google/models/{model}:predict"
        self.session = AuthorizedSession(credentials, max_refresh_attempts=0)
        self.dimensions = dimensions

    def __call__(self, text: str) -> list[float]:
        if not text.strip() or len(text) > 4000:
            raise ValueError("Unbounded embedding request")
        response = self.session.post(
            self.url,
            timeout=(3, 15),
            allow_redirects=False,
            json={
                "instances": [{"content": text}],
                "parameters": {
                    "outputDimensionality": self.dimensions,
                    "autoTruncate": False,
                },
            },
        )
        response.raise_for_status()
        values = response.json()["predictions"][0]["embeddings"]["values"]
        if len(values) != self.dimensions:
            raise ValueError("Unexpected embedding dimensions")
        return values
