"""Smoke test: reach the gateway and enter the configured agent."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from websockets.asyncio.client import connect

from .target import Target
from .tickets import mint_ws_ticket


async def _call(ws: Any, request_id: int, method: str, params: dict) -> dict:
    await ws.send(json.dumps({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}))
    for _ in range(20):
        message = json.loads(await asyncio.wait_for(ws.recv(), 10))
        if message.get("id") == request_id:
            return message
    raise TimeoutError(f"no reply to {method}")


async def run(target: Target) -> int:
    ticket = mint_ws_ticket(target.connection_id, target.hermes_src)
    async with connect(f"wss://{target.host}/api/ws?ticket={ticket}", open_timeout=10, proxy=None) as ws:
        describe = await _call(ws, 1, "runtime.describe", {})
        if "error" in describe:
            print(f"FAIL gateway answered with an error: {describe['error']}")
            return 1
        print(f"ok   gateway reachable at {target.host}")
        listing = await _call(ws, 2, "session.list", {"limit": 1, "profile": target.agent})
        if "error" in listing:
            print(f"FAIL agent {target.agent!r}: {listing['error'].get('message')}")
            return 1
        print(f"ok   agent {target.agent!r} reachable")
    return 0
