"""WebSocket endpoint and credentials for a connection saved in Hermes Desktop's registry."""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from urllib.parse import quote, urlsplit


@dataclass(frozen=True)
class Endpoint:
    """Where to dial and how to authenticate one WebSocket connection."""

    url: str
    headers: dict = field(default_factory=dict)


def resolve_endpoint(connection_id: str, hermes_src: Path, host: Optional[str] = None) -> Endpoint:
    """Build the gateway WebSocket URL for ``connection_id``.

    OAuth connections get a fresh single-use ticket (Hermes Desktop's stored sign-in); token
    connections use their saved session token. Either way the entry's extra headers (for example
    Cloudflare Access) are returned. ``host`` overrides the host in the saved URL.

    Hermes' own registry helpers are imported lazily so the rest of the package works (and is
    testable) without Hermes installed.
    """
    sys.path.insert(0, str(hermes_src))
    from hermes_cli import gateway_connections as store  # type: ignore

    snapshot = store.dial_snapshot(connection_id)
    base = snapshot.get("url")
    if not base:
        raise RuntimeError(f"connection {connection_id!r} has no gateway URL (SSH/local connections are not supported)")
    parsed = urlsplit(base)
    scheme = "wss" if parsed.scheme == "https" else "ws"
    netloc = host or parsed.netloc
    prefix = parsed.path.rstrip("/")

    if snapshot["entry"].get("authMode") == "oauth":
        from hermes_cli import gateway_connections_reach as reach  # type: ignore

        secret = reach.mint_ws_ticket(connection_id)
        query = "ticket"
    else:
        secret = snapshot.get("token")
        query = "token"
    if not secret:
        raise RuntimeError(f"connection {connection_id!r} has no usable credential (sign in again or save a token)")
    return Endpoint(f"{scheme}://{netloc}{prefix}/api/ws?{query}={quote(secret, safe='')}",
                    dict(snapshot.get("headers") or {}))
