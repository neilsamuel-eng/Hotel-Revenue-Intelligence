"""Local contract tests with a controlled model transport, zero cloud calls."""

import asyncio

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hotel_studio.access import Capabilities
from hotel_studio.investigation import build_graph
from hotel_studio.mcp_client import ToolFailure
from hotel_studio.vertex_advisor import Fact, VertexAdvisor, VertexFailure


def test_model_selected_routes_and_rule_checked_replanning():
    requests = []

    def provider(instructions, content, schema):
        requests.append(content)
        if "failed" in content:
            return {"retry": ["analytics"]}
        if "facts" in content:
            return {"fact_indices": [0]}
        question = content["question"]
        if "channels" in question:
            return {
                "intent": "insight",
                "scenario": "conference",
                "tools": ["channel_metrics"],
            }
        return {
            "intent": "policy",
            "scenario": "conference",
            "tools": ["search_policies"],
        }

    class Tools:
        calls: list[str] = []

        async def call(self, name, **arguments):
            self.calls.append(name)
            if name == "channel_metrics":
                if self.calls.count(name) == 1:
                    raise ToolFailure("bounded test failure")
                return {
                    "rows": [{"channel": "Direct", "revenue": 120.0, "bookings": 2}],
                    "start": "2017-08-01",
                    "end": "2017-08-31",
                    "currency": "EUR",
                    "basis": "Arrival cohort",
                    "source": "warehouse:channels",
                }
            if name == "search_policies":
                return {
                    "abstained": False,
                    "evidence": [
                        {
                            "source": "terms.html",
                            "quote": "Cancellation requires 48 hours.",
                        }
                    ],
                }
            raise AssertionError("Unselected tool was invoked")

    async def exercise():
        tools = Tools()
        graph = build_graph(
            tools,
            Capabilities("test-only-key-" * 4),
            InMemorySaver(),
            VertexAdvisor(provider),
        )
        for idx, (question, selected) in enumerate(
            (
                ("What distribution channels were used?", "channel_metrics"),
                ("What is the cancellation deadline?", "search_policies"),
            )
        ):
            state = await graph.ainvoke(
                {
                    "investigation": str(idx),
                    "actor": {"user": "tester", "hotel": "city", "write": False},
                    "question": question,
                    "stay": "2017-09-01",
                },
                {"configurable": {"thread_id": str(idx)}},
            )
            assert state["result"]["planning"] == "vertex"
            assert state["result"]["selected_tools"] == [selected]
            assert state["result"]["status"] == "answered"
            if selected == "channel_metrics":
                assert "Direct" in state["result"]["summary"]
                assert "EUR 120.00" in state["result"]["summary"]
                assert state["result"]["channel_revenue"]["rows"][0]["bookings"] == 2
        assert tools.calls == ["channel_metrics", "channel_metrics", "search_policies"]
        assert sum("failed" in request for request in requests) == 1

    asyncio.run(exercise())


def test_model_cannot_expand_retry_scope_or_invent_claims():
    async def exercise():
        advisor = VertexAdvisor(lambda *_: {"retry": ["operations"]})
        with pytest.raises(VertexFailure, match="retry"):
            await advisor.retry("Retry", ["analytics"])
        advisor = VertexAdvisor(lambda *_: {"fact_indices": [9999]})
        with pytest.raises(VertexFailure, match="not supported"):
            await advisor.respond(
                "What is room revenue?",
                [Fact("Room revenue was EUR 12.", "warehouse:test")],
            )
        advisor = VertexAdvisor(
            lambda *_: {
                "intent": "decision",
                "scenario": "conference",
                "tools": ["inventory"],
            }
        )
        with pytest.raises(VertexFailure, match="evidence policy"):
            await advisor.plan("Optimize the rate", {})

    asyncio.run(exercise())


def test_validation_cap_counts_attempts_before_provider_response(monkeypatch):
    from hotel_studio import vertex_advisor

    attempts = []

    class Transport:
        def __init__(self, credentials, **options):
            pass

        def post(self, *args, **kwargs):
            attempts.append(1)
            raise OSError("transport failed after dispatch")

    monkeypatch.setenv("HOTEL_ADVISOR_MODE", "vertex")
    monkeypatch.setenv("HOTEL_VERTEX_PROJECT", "hotel-revenue-test")
    monkeypatch.setenv("HOTEL_VERTEX_MODEL", "gemini-test")
    monkeypatch.setenv("HOTEL_VERTEX_VALIDATION_CALLS", "4")
    monkeypatch.setattr(
        vertex_advisor, "default", lambda **_: (object(), "hotel-revenue-test")
    )
    monkeypatch.setattr(vertex_advisor, "AuthorizedSession", Transport)
    advisor = vertex_advisor.configured_advisor()
    assert advisor is not None
    for _ in range(4):
        with pytest.raises(OSError):
            advisor.generate("instructions", {}, {})
    with pytest.raises(VertexFailure, match="limit reached"):
        advisor.generate("instructions", {}, {})
    assert len(attempts) == 4
