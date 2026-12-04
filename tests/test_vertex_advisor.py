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
                return {"rows": [{"channel": "Direct"}], "source": "warehouse:channels"}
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
