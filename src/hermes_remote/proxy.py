"""Local WebSocket proxy in front of a remote Hermes gateway.

The Hermes TUI/CLI can be pointed at a gateway with ``HERMES_TUI_GATEWAY_URL`` but it neither
mints the single-use ticket nor selects an agent. This proxy does both, per connection.
"""
from __future__ import annotations

import asyncio
import json
import logging

from websockets.asyncio.client import connect
from websockets.asyncio.server import ServerConnection, serve

from .device import DeviceBridge, describe
from .protocol import discover_scoped_methods, filter_server_message, inject_agent
from .target import Target
from .tickets import resolve_endpoint

log = logging.getLogger("hermes_remote.proxy")


DEVICE_DECLARATION_ID = "hermes-remote-device"


async def _relay(client: ServerConnection, target: Target, scoped: frozenset[str]) -> None:
    endpoint = await asyncio.to_thread(resolve_endpoint, target.connection_id, target.hermes_src, target.host)
    bridge = None
    if target.device != "off":
        bridge = DeviceBridge(describe(target.device, target.connection_id))
    async with connect(endpoint.url, additional_headers=endpoint.headers or None,
                       max_size=None, proxy=None, open_timeout=15) as upstream:
        running: set[asyncio.Task] = set()

        async def answer_device(request: dict) -> None:
            await upstream.send(json.dumps(await bridge.handle(request)))

        async def upstream_writer() -> None:
            async for raw in client:
                out = inject_agent(raw, target.agent, scoped)
                log.debug(">> %s", out[:400])
                await upstream.send(out)

        async def client_writer() -> None:
            async for raw in upstream:
                log.debug("<< %s", str(raw)[:400])
                if bridge is not None:
                    message = _parse(raw)
                    if message.get("id") == DEVICE_DECLARATION_ID:
                        continue  # our own declaration's reply
                    if str(message.get("method", "")).startswith("device.") and "id" in message:
                        task = asyncio.create_task(answer_device(message))
                        running.add(task)
                        task.add_done_callback(running.discard)
                        continue  # served here, never forwarded to the TUI
                out = filter_server_message(raw)
                if out is not None:
                    await client.send(out)

        if bridge is not None:
            await upstream.send(json.dumps({"jsonrpc": "2.0", "id": DEVICE_DECLARATION_ID,
                                            "method": "client.capabilities",
                                            "params": {"device": bridge.descriptor}}))
        tasks = [asyncio.create_task(upstream_writer()), asyncio.create_task(client_writer())]
        try:
            _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in pending:
                task.cancel()
        finally:
            for task in running:
                task.cancel()
            if bridge is not None:
                bridge.shutdown()


def _parse(raw) -> dict:
    try:
        message = json.loads(raw)
    except ValueError:
        return {}
    return message if isinstance(message, dict) else {}


async def run(target: Target) -> None:
    """Listen on a free loopback port, print it on stdout, and serve until cancelled."""
    scoped = discover_scoped_methods(target.hermes_src)

    async def handler(client: ServerConnection) -> None:
        await _relay(client, target, scoped)

    async with serve(handler, "127.0.0.1", 0, max_size=None) as server:
        print(server.sockets[0].getsockname()[1], flush=True)
        await asyncio.Future()
