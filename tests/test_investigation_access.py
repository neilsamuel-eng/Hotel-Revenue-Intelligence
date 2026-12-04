"""Test the token boundary and asynchronous tool control behavior."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
import pytest

from hotel_studio.access import Capabilities, Principal
from hotel_studio.mcp_client import ToolClient, ToolFailure


def test_capability_scope_purpose_expiry_and_exact_approval():
    identity = Principal("subject", "city", True)
    tokens = Capabilities("test-key-" * 5)
    assert (
        tokens.verify(tokens.issue(identity, "tools", 30), "tools", hotel="city")
        == identity
    )
    cases = (
        (tokens.issue(identity, "tools", -1), "tools", {}),
        (tokens.issue(identity, "tools", 30), "tools", {"hotel": "resort"}),
        (tokens.issue(identity, "session", 30), "tools", {}),
        (
            tokens.issue(identity, "approval", 30, "apply:id:hash"),
            "approval",
            {"intent": "rollback:id:hash"},
        ),
    )
    for token, purpose, arguments in cases:
        with pytest.raises(PermissionError):
            tokens.verify(token, purpose, **arguments)


class FlakyTool:
    def __init__(self):
        self.attempts = 0

    async def call_tool(self, name, arguments):
        self.attempts += 1
        if self.attempts == 1:
            raise httpx.ConnectError("temporary tool outage")
        return SimpleNamespace(isError=False, structuredContent={"ok": True})


class CancellableTool:
    def __init__(self):
        self.started = asyncio.Event()
        self.cancelled = asyncio.Event()

    async def call_tool(self, name, arguments):
        self.started.set()
        try:
            await asyncio.Future()
        finally:
            self.cancelled.set()


def test_safe_retry_write_nonretry_and_cancellation(monkeypatch):
    async def exercise():
        read, write, slow = FlakyTool(), FlakyTool(), CancellableTool()
        sessions = {"inventory": read, "apply_strategy": write, "daily_metrics": slow}

        @asynccontextmanager
        async def connected(endpoint, token):
            yield sessions[endpoint], None

        monkeypatch.setattr("hotel_studio.mcp_client.open_session", connected)
        client = ToolClient({name: name for name in sessions}, {}, "test-token")
        assert await client.call("inventory") == {"ok": True}
        assert read.attempts == 2
        with pytest.raises(ToolFailure):
            await client.call("apply_strategy")
        assert write.attempts == 1
        task = asyncio.create_task(client.call("daily_metrics"))
        await slow.started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert slow.cancelled.is_set()

    asyncio.run(exercise())
