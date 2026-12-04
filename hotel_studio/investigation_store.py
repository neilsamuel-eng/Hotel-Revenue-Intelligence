"""Transactional invites, quotas and simulated PMS strategy operations."""

import json
import secrets
from datetime import datetime, timezone
from uuid import uuid4

from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from .access import Principal, digest

_SCHEMA = """
CREATE TABLE IF NOT EXISTS studio_invite (
  id text PRIMARY KEY, token_digest text UNIQUE NOT NULL, hotel text NOT NULL,
  allow_write boolean NOT NULL, expires timestamptz NOT NULL, used boolean NOT NULL DEFAULT false,
  investigations integer NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS studio_usage (period_key text PRIMARY KEY, used integer NOT NULL);
CREATE TABLE IF NOT EXISTS studio_investigation (
  id text PRIMARY KEY, actor text NOT NULL, hotel text NOT NULL
);
CREATE TABLE IF NOT EXISTS studio_strategy (
  id text PRIMARY KEY, actor text NOT NULL, hotel text NOT NULL, strategy_hash text NOT NULL,
  payload jsonb NOT NULL, status text NOT NULL DEFAULT 'proposed'
);
CREATE TABLE IF NOT EXISTS studio_pms (
  actor text NOT NULL, hotel text NOT NULL, stay date NOT NULL,
  strategy text NOT NULL REFERENCES studio_strategy(id),
  price numeric NOT NULL CHECK (price>0), booking_limit integer NOT NULL CHECK (booking_limit>0),
  PRIMARY KEY (actor,hotel,stay)
);
CREATE TABLE IF NOT EXISTS studio_audit (
  strategy text NOT NULL REFERENCES studio_strategy(id), action text NOT NULL, actor text NOT NULL,
  hotel text NOT NULL, strategy_hash text NOT NULL, created timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (strategy, action)
);
"""


class QuotaExceeded(ValueError):
    pass


class InvestigationStore:
    def __init__(self, pool: AsyncConnectionPool, *, daily: int, monthly: int):
        if not 1 <= daily <= monthly:
            raise ValueError("Invalid investigation quotas")
        self.pool, self.daily, self.monthly = pool, daily, monthly

    async def setup(self) -> None:
        async with self.pool.connection() as conn:
            await conn.execute(_SCHEMA)

    async def invite(self, hotel: str, write: bool, expires: datetime) -> str:
        token = secrets.token_urlsafe(32)
        async with self.pool.connection() as conn:
            await conn.execute(
                "INSERT INTO studio_invite(id,token_digest,hotel,allow_write,expires) VALUES (%s,%s,%s,%s,%s)",
                (uuid4().hex, digest(token), hotel, write, expires),
            )
        return token

    async def redeem(self, token: str) -> Principal:
        async with self.pool.connection() as conn:
            row = await (
                await conn.execute(
                    """UPDATE studio_invite SET used=true WHERE token_digest=%s AND NOT used
                AND expires > now() RETURNING id,hotel,allow_write""",
                    (digest(token),),
                )
            ).fetchone()
        if row is None:
            raise PermissionError("Invalid or expired invitation")
        return Principal(*row)

    async def active(self, actor: Principal) -> None:
        async with self.pool.connection() as conn:
            row = await (
                await conn.execute(
                    "SELECT 1 FROM studio_invite WHERE id=%s AND hotel=%s AND used AND expires > now()",
                    (actor.user, actor.hotel),
                )
            ).fetchone()
        if row is None:
            raise PermissionError("Expired session")

    async def remaining(self, actor: Principal) -> int:
        async with self.pool.connection() as conn:
            row = await (
                await conn.execute(
                    "SELECT investigations FROM studio_invite WHERE id=%s AND hotel=%s AND used AND expires>now()",
                    (actor.user, actor.hotel),
                )
            ).fetchone()
        if row is None:
            raise PermissionError("Expired session")
        return max(0, 5 - row[0])

    async def create(self, actor: Principal) -> str:
        now = datetime.now(timezone.utc)
        investigation = uuid4().hex
        async with self.pool.connection() as conn, conn.transaction():
            row = await (
                await conn.execute(
                    """UPDATE studio_invite SET investigations=investigations+1
                WHERE id=%s AND hotel=%s AND used AND expires>now() AND investigations<5 RETURNING id""",
                    (actor.user, actor.hotel),
                )
            ).fetchone()
            if row is None:
                raise QuotaExceeded("Invitation investigation limit reached")
            for key, cap in (
                (now.strftime("%Y-%m"), self.monthly),
                (now.date().isoformat(), self.daily),
            ):
                row = await (
                    await conn.execute(
                        """INSERT INTO studio_usage VALUES (%s,1) ON CONFLICT (period_key)
                    DO UPDATE SET used=studio_usage.used+1 WHERE studio_usage.used < %s RETURNING used""",
                        (key, cap),
                    )
                ).fetchone()
                if row is None:
                    raise QuotaExceeded("Global investigation limit reached")
            await conn.execute(
                "INSERT INTO studio_investigation VALUES (%s,%s,%s)",
                (investigation, actor.user, actor.hotel),
            )
        return investigation

    async def owns(self, investigation: str, actor: Principal) -> None:
        async with self.pool.connection() as conn:
            row = await (
                await conn.execute(
                    "SELECT 1 FROM studio_investigation WHERE id=%s AND actor=%s AND hotel=%s",
                    (investigation, actor.user, actor.hotel),
                )
            ).fetchone()
        if row is None:
            raise PermissionError("Investigation access denied")

    async def propose(
        self, investigation: str, actor: Principal, payload: dict
    ) -> dict:
        await self.owns(investigation, actor)
        strategy_hash = digest(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        )
        async with self.pool.connection() as conn:
            await conn.execute(
                """INSERT INTO studio_strategy(id,actor,hotel,strategy_hash,payload)
                VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING""",
                (investigation, actor.user, actor.hotel, strategy_hash, Jsonb(payload)),
            )
            row = await (
                await conn.execute(
                    "SELECT strategy_hash FROM studio_strategy WHERE id=%s",
                    (investigation,),
                )
            ).fetchone()
            if row != (strategy_hash,):
                raise ValueError("A different proposal already exists")
        return {
            "strategy_id": investigation,
            "strategy_hash": strategy_hash,
            "payload": payload,
        }

    async def transition(
        self, strategy: str, actor: Principal, strategy_hash: str, action: str
    ) -> dict:
        expected, target = {
            "apply": ("proposed", "applied"),
            "rollback": ("applied", "rolled_back"),
        }[action]
        async with self.pool.connection() as conn, conn.transaction():
            row = await (
                await conn.execute(
                    """SELECT status,payload FROM studio_strategy WHERE id=%s AND actor=%s AND hotel=%s
                AND strategy_hash=%s FOR UPDATE""",
                    (strategy, actor.user, actor.hotel, strategy_hash),
                )
            ).fetchone()
            if row is None:
                raise PermissionError("Proposal access denied")
            audit = await (
                await conn.execute(
                    "SELECT 1 FROM studio_audit WHERE strategy=%s AND action=%s",
                    (strategy, action),
                )
            ).fetchone()
            if audit:
                return {
                    "strategy_id": strategy,
                    "status": row[0],
                    "replayed": True,
                    "simulated": True,
                }
            if row[0] != expected:
                raise ValueError("Invalid strategy transition")
            simulation = row[1]
            if action == "apply":
                candidate = simulation["optimized"]["strategy"]
                changed = await conn.execute(
                    """INSERT INTO studio_pms VALUES (%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (actor,hotel,stay) DO NOTHING""",
                    (
                        actor.user,
                        actor.hotel,
                        simulation["date"],
                        strategy,
                        candidate["price"],
                        candidate["booking_limit"],
                    ),
                )
            else:
                changed = await conn.execute(
                    "DELETE FROM studio_pms WHERE actor=%s AND hotel=%s AND strategy=%s",
                    (actor.user, actor.hotel, strategy),
                )
            if changed.rowcount != 1:
                raise ValueError("Simulated inventory strategy conflict")
            await conn.execute(
                "UPDATE studio_strategy SET status=%s WHERE id=%s", (target, strategy)
            )
            await conn.execute(
                "INSERT INTO studio_audit(strategy,action,actor,hotel,strategy_hash) VALUES (%s,%s,%s,%s,%s)",
                (strategy, action, actor.user, actor.hotel, strategy_hash),
            )
        return {
            "strategy_id": strategy,
            "status": target,
            "replayed": False,
            "simulated": True,
        }

    async def simulated_inventory(self, actor: Principal, stay: str) -> dict | None:
        async with self.pool.connection() as conn:
            row = await (
                await conn.execute(
                    "SELECT price,booking_limit FROM studio_pms WHERE actor=%s AND hotel=%s AND stay=%s",
                    (actor.user, actor.hotel, stay),
                )
            ).fetchone()
        return {"price": float(row[0]), "booking_limit": row[1]} if row else None
