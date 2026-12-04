"""Issue one local, single-use session invitation without logging its value."""

import argparse
import asyncio
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .mcp_servers import pool, services
from .serve import configure_event_loop
from .settings import load_settings


async def issue(hotel: str, allow_write: bool, lifetime: int, path: Path) -> None:
    destination = path.resolve()
    if not destination.is_relative_to(Path("data/local").resolve()):
        raise ValueError("Use a destination inside ignored data/local")
    async with pool() as database:
        store = services(database).store
        await store.setup()
        expires = datetime.now(timezone.utc) + timedelta(minutes=lifetime)
        with os.fdopen(
            os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
        ) as stream:
            token = await store.invite(hotel, allow_write, expires)
            stream.write(token)
    print(f"Invitation stored in {destination.name}")


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--hotel", required=True, choices=sorted(load_settings().hotels.values())
    )
    cli.add_argument("--allow-write", action="store_true")
    cli.add_argument("--minutes", type=int, choices=range(1, 61), default=30)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    configure_event_loop()
    asyncio.run(issue(args.hotel, args.allow_write, args.minutes, args.output))


if __name__ == "__main__":
    main()
