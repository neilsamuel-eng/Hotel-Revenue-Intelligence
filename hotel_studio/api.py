"""FastAPI transport for scoped investigations and simulated approvals."""

import asyncio
import json
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import date
from time import perf_counter
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Request, Response
from fastapi.responses import StreamingResponse
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel, ConfigDict, Field

from .access import Principal
from .investigation import build_graph
from .investigation_store import QuotaExceeded
from .mcp_client import ToolFailure, connect_tools
from .mcp_servers import pool, services
from .vertex_advisor import configured_advisor

COOKIE = "__Host-hotel-session"
Identifier = Annotated[str, Path(pattern=r"^[a-f0-9]{32}$")]


class Redeem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=40, max_length=100)


class InvestigationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=4, max_length=500)
    stay: date | None = None
    follow_up: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    strategy_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    approved: bool = Field(strict=True)


def configuration(investigation: str) -> dict:
    return {"configurable": {"thread_id": investigation}, "recursion_limit": 20}


def event(kind: str, data: dict, sequence: int) -> str:
    serial = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    return f"id: {sequence}\nevent: {kind}\ndata: {serial}\n\n"


def create_app() -> FastAPI:
    database = pool()
    runtime = services(database)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        checkpoint_pool = AsyncConnectionPool(
            os.environ["HOTEL_DATABASE_DSN"],
            open=False,
            min_size=1,
            max_size=4,
            timeout=5,
            kwargs={
                "autocommit": True,
                "prepare_threshold": 0,
                "row_factory": dict_row,
                "client_encoding": "UTF8",
            },
        )
        async with database, checkpoint_pool:
            await runtime.store.setup()
            async with connect_tools(
                os.environ.get("HOTEL_MCP_URL", "http://127.0.0.1:8561"),
                runtime.security.transport_token(),
            ) as tools:
                checkpointer = AsyncPostgresSaver(
                    checkpoint_pool,
                    serde=JsonPlusSerializer(allowed_msgpack_modules=()),
                )
                await checkpointer.setup()
                app.state.graph = build_graph(
                    tools, runtime.security, checkpointer, configured_advisor()
                )
                app.state.tools = tools
                yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    async def identity(request: Request) -> Principal:
        try:
            principal = runtime.security.verify(
                request.cookies.get(COOKIE, ""), "session"
            )
            await runtime.store.active(principal)
        except PermissionError:
            raise HTTPException(401, "Authentication required") from None
        if request.method != "GET":
            try:
                csrf = runtime.security.verify(
                    request.headers.get("X-CSRF-Token", ""), "csrf"
                )
                if csrf != principal:
                    raise PermissionError()
            except PermissionError:
                raise HTTPException(403, "Invalid CSRF token") from None
        return principal

    Actor = Annotated[Principal, Depends(identity)]

    async def scoped(investigation: str, actor: Principal) -> None:
        try:
            await runtime.store.owns(investigation, actor)
        except PermissionError:
            raise HTTPException(404, "Investigation unavailable") from None

    @asynccontextmanager
    async def lock(investigation: str):
        async with database.connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT pg_try_advisory_xact_lock(hashtextextended(%s,0))",
                    (investigation,),
                )
            ).fetchone()
            if not row[0]:
                raise HTTPException(409, "Investigation already running")
            yield

    @app.get("/health")
    async def health() -> dict:
        return {"ok": True}

    @app.post("/sessions")
    async def session(body: Redeem, response: Response) -> dict:
        try:
            actor = await runtime.store.redeem(body.token)
        except PermissionError:
            raise HTTPException(401, "Invalid invitation") from None
        response.set_cookie(
            COOKIE,
            runtime.security.issue(actor, "session", 3600),
            secure=True,
            httponly=True,
            samesite="strict",
            max_age=3600,
            path="/",
        )
        response.headers["Cache-Control"] = "no-store"
        return {
            "hotel": actor.hotel,
            "can_approve": actor.write,
            "remaining_investigations": await runtime.store.remaining(actor),
            "csrf_token": runtime.security.issue(actor, "csrf", 3600),
        }

    @app.post("/investigations", status_code=201)
    async def create(
        body: InvestigationRequest, request: Request, actor: Actor
    ) -> dict:
        prior = {}
        if body.follow_up:
            await scoped(body.follow_up, actor)
            prior_state = await request.app.state.graph.aget_state(
                configuration(body.follow_up)
            )
            result = prior_state.values.get("result", {})
            if result.get("status") in {
                "answered",
                "approval_required",
                "applied",
                "rolled_back",
                "declined",
            }:
                prior = {
                    "scenario": result.get("scenario"),
                    "question": prior_state.values["question"],
                    "kind": result.get("kind"),
                    "channel_period": {
                        key: result["channel_revenue"][key] for key in ("start", "end")
                    }
                    if result.get("channel_revenue")
                    else None,
                    "parent": body.follow_up,
                    "stay": prior_state.values["stay"],
                }
        stay = body.stay.isoformat() if body.stay else prior.get("stay")
        if not stay:
            raise HTTPException(
                422, "A stay date or completed follow-up context is required"
            )
        try:
            investigation = await runtime.store.create(actor)
        except QuotaExceeded as error:
            raise HTTPException(429, str(error)) from None
        initial = {
            "investigation": investigation,
            "actor": asdict(actor),
            "stay": stay,
            "question": body.question,
            "prior": prior,
        }
        await request.app.state.graph.aupdate_state(
            configuration(investigation), initial, as_node="__start__"
        )
        return {
            "investigation_id": investigation,
            "remaining_investigations": await runtime.store.remaining(actor),
        }

    @app.get("/investigations/{investigation}/events")
    async def events(investigation: Identifier, request: Request, actor: Actor):
        await scoped(investigation, actor)
        graph = request.app.state.graph
        config = configuration(investigation)
        try:
            after = max(0, int(request.headers.get("Last-Event-ID", "0")))
        except ValueError:
            raise HTTPException(400, "Invalid Last-Event-ID") from None

        async def stream():
            sequence = after
            started = perf_counter()
            try:
                async with lock(investigation):
                    snapshot = await graph.aget_state(config)
                    if snapshot.next and not snapshot.interrupts:
                        async with asyncio.timeout(85):
                            async for step in graph.astream(
                                None, config, stream_mode="updates"
                            ):
                                for node in step:
                                    if node.startswith("__"):
                                        continue
                                    sequence += 1
                                    update = step[node] or {}
                                    yield event(
                                        "progress",
                                        {
                                            "stage": node,
                                            "elapsed_ms": round(
                                                (perf_counter() - started) * 1000
                                            ),
                                            "specialists": update.get("selected", []),
                                            "tools": update.get("calls", []),
                                            "replans": update.get("replans", 0),
                                        },
                                        sequence,
                                    )
                        snapshot = await graph.aget_state(config)
                    result = snapshot.values.get(
                        "result", {"status": "insufficient_evidence"}
                    )
                    sequence += 1
                    yield event(
                        "result",
                        {**result, "tools_used": snapshot.values.get("calls", [])},
                        sequence,
                    )
            except (TimeoutError, ToolFailure, HTTPException):
                sequence += 1
                yield event("error", {"status": "unavailable"}, sequence)
            yield event("complete", {"investigation_id": investigation}, sequence + 1)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    @app.post("/investigations/{investigation}/approval")
    async def approve(
        investigation: Identifier, body: Approval, request: Request, actor: Actor
    ) -> dict:
        await scoped(investigation, actor)
        if body.approved and not actor.write:
            raise HTTPException(403, "Approval permission required")
        graph = request.app.state.graph
        config = configuration(investigation)
        async with lock(investigation):
            snapshot = await graph.aget_state(config)
            proposal = snapshot.values.get("proposal", {})
            if proposal.get("strategy_hash") != body.strategy_hash:
                raise HTTPException(
                    409, "Approval does not match the proposed strategy"
                )
            if not snapshot.interrupts:
                result = snapshot.values.get("result", {})
                if result.get("receipt") and body.approved:
                    return {**result, "replayed": True}
                raise HTTPException(409, "No pending approval")
            try:
                async with asyncio.timeout(30):
                    state = await graph.ainvoke(Command(resume=body.approved), config)
            except TimeoutError:
                raise HTTPException(503, "Approval result unavailable") from None
            return state["result"]

    @app.post("/investigations/{investigation}/rollback")
    async def rollback(
        investigation: Identifier, body: Approval, request: Request, actor: Actor
    ) -> dict:
        await scoped(investigation, actor)
        if not body.approved or not actor.write:
            raise HTTPException(403, "Explicit rollback approval required")
        try:
            return await request.app.state.tools.call(
                "rollback_strategy",
                hotel=actor.hotel,
                strategy=investigation,
                strategy_hash=body.strategy_hash,
                credential=runtime.security.issue(actor, "tools", 60),
                approval=runtime.security.issue(
                    actor,
                    "approval",
                    60,
                    f"rollback:{investigation}:{body.strategy_hash}",
                ),
            )
        except ToolFailure:
            raise HTTPException(409, "Rollback rejected") from None

    return app
