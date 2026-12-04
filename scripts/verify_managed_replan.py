"""Verify genuine managed Vertex replanning with one controlled read failure."""

import argparse
import asyncio
import json
import os
from dataclasses import asdict
from datetime import datetime, timedelta, timezone

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from hotel_studio.investigation import build_graph
from hotel_studio.mcp_client import ToolClient, ToolFailure, connect_tools
from hotel_studio.mcp_servers import pool, services
from hotel_studio.vertex_advisor import configured_advisor


class ControlledFailure:
    """Inject a single safe read fault. All other calls use real MCP sessions."""

    def __init__(self, tools: ToolClient):
        self.tools = tools
        self.injected = False

    async def call(self, name: str, **arguments) -> dict:
        if name == "demand_forecast" and not self.injected:
            self.injected = True
            raise ToolFailure(
                "Managed smoke: controlled first forecast read unavailable"
            )
        return await self.tools.call(name, **arguments)


async def run() -> None:
    advisor = configured_advisor()
    if advisor is None:
        raise RuntimeError("Managed smoke requires enabled Vertex mode")
    async with pool() as database:
        runtime = services(database)
        end = datetime.now(timezone.utc) + timedelta(minutes=10)
        invite = await runtime.store.invite(
            runtime.settings.conference_hotel_id, False, end
        )
        principal = await runtime.store.redeem(invite)
        investigation = await runtime.store.create(principal)
        async with (
            AsyncPostgresSaver.from_conn_string(
                os.environ["HOTEL_DATABASE_DSN"]
            ) as checkpoint,
            connect_tools(
                os.environ["HOTEL_MCP_URL"], runtime.security.transport_token()
            ) as tools,
        ):
            injected = ControlledFailure(tools)
            graph = build_graph(injected, runtime.security, checkpoint, advisor)
            state = await graph.ainvoke(
                {
                    "investigation": investigation,
                    "actor": asdict(principal),
                    "question": "Optimize the rate and booking limit for the conference. The forecast is required.",
                    "stay": "2017-09-01",
                },
                {"configurable": {"thread_id": investigation}, "recursion_limit": 20},
            )
        result = state.get("result", {})
        if (
            not injected.injected
            or state.get("replans") != 1
            or state.get("calls", []).count("demand_forecast") != 2
            or result.get("planning") != "vertex"
            or result.get("status") != "approval_required"
            or not result.get("summary_sources")
            or "apply_strategy" in state.get("calls", [])
        ):
            raise RuntimeError(
                "A real bounded Vertex replan and grounded approval pause were not observed"
            )
        print(
            json.dumps(
                {
                    "live_vertex": True,
                    "replans": 1,
                    "executed_tools": state["calls"],
                    "sources": result["summary_sources"],
                    "status": result["status"],
                },
                indent=2,
            )
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-approved-managed-validation", required=True, action="store_true"
    )
    parser.parse_args()
    asyncio.run(run())


if __name__ == "__main__":
    main()
