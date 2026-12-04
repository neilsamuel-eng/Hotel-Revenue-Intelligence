"""Loopback entry point shared by local HTTP services."""

import argparse
import asyncio
import sys

import uvicorn


def configure_event_loop() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    return asyncio.SelectorEventLoop()


def http_loop() -> str:
    if sys.platform == "win32":
        return "hotel_studio.serve:selector_loop_factory"
    return "auto"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service", choices=["api", "mcp"])
    parser.add_argument("--port", type=int)
    parser.add_argument("--container", action="store_true")
    args = parser.parse_args()
    target, default_port = {
        "api": ("hotel_studio.api:create_app", 8560),
        "mcp": ("hotel_studio.mcp_servers:http_app", 8561),
    }[args.service]
    configure_event_loop()
    uvicorn.run(
        target,
        factory=True,
        loop=http_loop(),
        host="0.0.0.0" if args.container else "127.0.0.1",
        port=args.port or default_port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
