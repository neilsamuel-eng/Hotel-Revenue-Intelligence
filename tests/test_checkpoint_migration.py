"""Check that a patched saver reads legacy PostgreSQL checkpoint state."""

import asyncio
import os
import secrets
import subprocess
from datetime import date
from pathlib import Path

import psycopg
import pytest
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg import sql
from psycopg.conninfo import make_conninfo

LEGACY_WRITER = """
import asyncio
import os
from datetime import date
from langgraph.checkpoint.base import empty_checkpoint
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

async def write():
    async with AsyncPostgresSaver.from_conn_string(os.environ["HOTEL_TEST_LEGACY_DSN"]) as saver:
        await saver.setup()
        checkpoint = empty_checkpoint()
        checkpoint["channel_values"] = {
            "stay": date(2017, 9, 1),
            "prior": {"scenario": "conference"},
            "proposal": {"strategy_hash": "a" * 64},
        }
        checkpoint["channel_versions"] = dict.fromkeys(checkpoint["channel_values"], 1)
        await saver.aput(
            {"configurable": {"thread_id": "migration", "checkpoint_ns": ""}},
            checkpoint, {"source": "update", "step": 1, "writes": {}, "parents": {}},
            checkpoint["channel_versions"],
        )
asyncio.run(write())
"""


def test_legacy_postgres_checkpoint_survives_strict_upgrade(monkeypatch):
    legacy = os.getenv("HOTEL_TEST_LEGACY_PYTHON")
    user = os.getenv("HOTEL_TEST_POSTGRES_USER")
    if not legacy or not user:
        pytest.skip("Requires the isolated legacy interpreter and PostgreSQL fixture")
    dsn = make_conninfo(
        host="127.0.0.1",
        port=5547,
        dbname="postgres",
        user=user,
        password=Path("data/local/postgres-password").read_text().strip(),
    )
    schema = "security_migration_" + secrets.token_hex(6)
    scoped = make_conninfo(dsn, options=f"-c search_path={schema},public")
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        monkeypatch.setenv("HOTEL_TEST_LEGACY_DSN", scoped)
        command = LEGACY_WRITER
        if os.name == "nt":
            setup = "import asyncio;asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())\n"
            command = setup + command
        subprocess.run([legacy, "-c", command], check=True, timeout=30)

        async def read():
            async with AsyncPostgresSaver.from_conn_string(
                scoped, serde=JsonPlusSerializer(allowed_msgpack_modules=())
            ) as saver:
                await saver.setup()
                saved = await saver.aget_tuple(
                    {"configurable": {"thread_id": "migration", "checkpoint_ns": ""}}
                )
                assert saved is not None
                assert saved.checkpoint["channel_values"] == {
                    "stay": date(2017, 9, 1),
                    "prior": {"scenario": "conference"},
                    "proposal": {"strategy_hash": "a" * 64},
                }

        loop_factory = asyncio.SelectorEventLoop if os.name == "nt" else None
        with asyncio.Runner(loop_factory=loop_factory) as runner:
            runner.run(read())
    finally:
        with psycopg.connect(dsn, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )
