"""Check graph scheduling independently from transport integration."""

import asyncio

from langgraph.checkpoint.memory import InMemorySaver

from hotel_studio.access import Capabilities
from hotel_studio.investigation import build_graph
from hotel_studio.mcp_client import ToolFailure


def test_supervisor_overlaps_specialists_and_retries_only_failed_branch():
    async def exercise():
        started = set()
        barrier = asyncio.Event()
        invoked = []

        class Probe:
            async def call(self, name, **arguments):
                invoked.append(name)
                if name in {"daily_metrics", "demand_forecast", "search_policies"}:
                    started.add(name)
                    if len(started) == 3:
                        barrier.set()
                    await asyncio.wait_for(barrier.wait(), 2)
                if name == "daily_metrics":
                    return {"rows": [1]}
                if name == "market_events":
                    return {"event": "test conference"}
                if name == "search_policies":
                    return {"abstained": False}
                if name == "demand_forecast":
                    raise ToolFailure("deliberate model transport failure")
                return {}

        graph = build_graph(
            Probe(), Capabilities("test-only-secret-" * 3), InMemorySaver()
        )
        config = {"configurable": {"thread_id": "scheduling-test"}}
        output = await graph.ainvoke(
            {
                "investigation": "test",
                "actor": {"user": "analyst", "hotel": "city", "write": False},
                "stay": "2017-09-01",
                "question": "What about that?",
                "prior": {"scenario": "competitor"},
            },
            config,
        )
        assert started == {"daily_metrics", "demand_forecast", "search_policies"}
        assert output["scenario"] == "competitor"
        assert output["replans"] == 1
        assert output["result"] == {"status": "tool_failure"}
        assert invoked.count("daily_metrics") == invoked.count("search_policies") == 1
        assert invoked.count("demand_forecast") == 2
        assert len(output["calls"]) == 8
        assert "optimize_strategy" not in invoked

    asyncio.run(exercise())
