"""Discover internal MCP services and expose bounded asynchronous tool calls."""

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextContent

from .mcp_servers import SERVERS

log = logging.getLogger(__name__)
WRITES = frozenset({"propose_strategy", "apply_strategy", "rollback_strategy"})


class ToolFailure(RuntimeError):
    pass


@asynccontextmanager
async def open_session(endpoint: str, token: str):
    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        follow_redirects=False,
        trust_env=False,
        timeout=25,
    ) as http:
        async with streamable_http_client(endpoint, http_client=http) as (
            read,
            write,
            _,
        ):
            async with ClientSession(read, write) as session:
                hello = await session.initialize()
                yield session, hello


class ToolClient:
    def __init__(self, tools: dict[str, str], capabilities: dict, token: str):
        self.tools, self.capabilities, self._token = tools, capabilities, token

    async def call(self, name: str, **arguments) -> dict:
        try:
            endpoint = self.tools[name]
        except KeyError:
            raise ToolFailure(f"Tool unavailable: {name}") from None
        for attempt in range(1 if name in WRITES else 2):
            try:
                async with asyncio.timeout(25):
                    async with open_session(endpoint, self._token) as (session, _):
                        result = await session.call_tool(name, arguments)
                if result.isError:
                    raise ToolFailure("MCP server rejected the call")
                payload = result.structuredContent
                if payload is None and len(result.content) == 1:
                    content = result.content[0]
                    if isinstance(content, TextContent):
                        payload = json.loads(content.text)
                if not isinstance(payload, dict):
                    raise ValueError("Expected an object")
            except Exception as error:
                retryable = isinstance(error, (TimeoutError, httpx.TransportError))
                if isinstance(error, ExceptionGroup):
                    retryable = (
                        error.split((TimeoutError, httpx.TransportError))[1] is None
                    )
                if retryable and name not in WRITES and attempt == 0:
                    continue
                category = "tool_unavailable" if retryable else "tool_rejected"
                log.warning(category, extra={"tool_name": name})
                raise ToolFailure(f"Tool rejected or unavailable: {name}") from None
            log.info("tool_completed", extra={"tool_name": name})
            return payload
        raise ToolFailure(f"Tool unavailable: {name}")


@asynccontextmanager
async def connect_tools(base_url: str, token: str):
    endpoint = urlsplit(base_url)
    hosts = {"127.0.0.1", "::1", "localhost"}
    if os.getenv("HOTEL_PRIVATE_MCP") == "1":
        hosts.add("advisor-mcp")
    if (
        endpoint.scheme != "http"
        or endpoint.hostname not in hosts
        or endpoint.username
        or endpoint.password
        or endpoint.query
        or endpoint.fragment
        or endpoint.path.rstrip("/")
    ):
        raise ValueError(
            "Internal MCP transport requires a loopback or private service URL"
        )
    tools, capabilities = {}, {}
    for name in SERVERS:
        address = f"{base_url.rstrip('/')}/{name}/"
        async with open_session(address, token) as (session, hello):
            if hello.capabilities.tools is None:
                raise ToolFailure(f"MCP server does not expose tools: {name}")
            capabilities[name] = {
                "protocol": hello.protocolVersion,
                "resources": hello.capabilities.resources is not None,
                "prompts": hello.capabilities.prompts is not None,
            }
            page = await session.list_tools()
            while True:
                for declared in page.tools:
                    if declared.name in tools:
                        raise ToolFailure(f"Duplicate MCP tool: {declared.name}")
                    tools[declared.name] = address
                if page.nextCursor is None:
                    break
                page = await session.list_tools(cursor=page.nextCursor)
    yield ToolClient(tools, capabilities, token)
