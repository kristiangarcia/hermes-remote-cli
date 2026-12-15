"""Single-use WebSocket tickets for a connection saved in Hermes Desktop."""
from __future__ import annotations

import sys
from pathlib import Path


def mint_ws_ticket(connection_id: str, hermes_src: Path) -> str:
    """Mint a one-use ticket using the sign-in Hermes Desktop stores for ``connection_id``.

    Imports Hermes' own helper lazily so the rest of the package works (and is testable)
    without Hermes installed.
    """
    sys.path.insert(0, str(hermes_src))
    from hermes_cli import gateway_connections_reach as reach  # type: ignore

    ticket = reach.mint_ws_ticket(connection_id)
    if not ticket:
        raise RuntimeError(f"connection {connection_id!r} does not use ticket authentication")
    return ticket
