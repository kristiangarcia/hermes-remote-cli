"""Local WebSocket proxy in front of a remote Hermes gateway.

The Hermes TUI/CLI can be pointed at a gateway with ``HERMES_TUI_GATEWAY_URL`` but it neither
mints the single-use ticket nor selects an agent. This proxy does both, per connection.
"""
from __future__ import annotations

import asyncio
import logging

from websockets.asyncio.client import connect
from websockets.asyncio.server import ServerConnection, serve

from .protocol import discover_scoped_methods, filter_server_message, inject_agent
from .target import Target
from .tickets import resolve_endpoint

log = logging.getLogger("hermes_remote.proxy")


async def _relay(client: ServerConnection, target: Target, scoped: frozenset[str]) -> None:
    endpoint = await asyncio.to_thread(resolve_endpoint, target.connection_id, target.hermes_src, target.host)
    async with connect(endpoint.url, additional_headers=endpoint.headers or None,
                       max_size=None, proxy=None, open_timeout=15) as upstream:
        async def upstream_writer() -> None:
            async for raw in client:
                out = inject_agent(raw, target.agent, scoped)
                log.debug(">> %s", out[:400])
                await upstream.send(out)

        async def client_writer() -> None:
            async for raw in upstream:
                log.debug("<< %s", str(raw)[:400])
                out = filter_server_message(raw)
                if out is not None:
                    await client.send(out)

        tasks = [asyncio.create_task(upstream_writer()), asyncio.create_task(client_writer())]
        _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()


async def run(target: Target) -> None:
    """Listen on a free loopback port, print it on stdout, and serve until cancelled."""
    scoped = discover_scoped_methods(target.hermes_src)

    async def handler(client: ServerConnection) -> None:
        await _relay(client, target, scoped)

    async with serve(handler, "127.0.0.1", 0, max_size=None) as server:
        print(server.sockets[0].getsockname()[1], flush=True)
        await asyncio.Future()
