"""Entry point: ``python -m hermes_remote {proxy,check}``."""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

from .target import Target


def _target(args: argparse.Namespace) -> Target:
    return Target(args.connection_id, args.agent, Path(args.hermes_src), args.host, args.device)


def main(argv: list[str] | None = None) -> int:
    env = os.environ
    parser = argparse.ArgumentParser(prog="hermes_remote")
    parser.add_argument("command", choices=("proxy", "check"))
    parser.add_argument("--connection-id", default=env.get("HERMES_REMOTE_CONNECTION_ID"),
                        help="id of the connection saved in Hermes Desktop")
    parser.add_argument("--host", default=env.get("HERMES_REMOTE_HOST") or None,
                        help="override the host of the saved connection URL (optional)")
    parser.add_argument("--agent", default=env.get("HERMES_REMOTE_AGENT", "default"))
    parser.add_argument("--hermes-src", default=env.get(
        "HERMES_REMOTE_HERMES_SRC", str(Path.home() / ".hermes" / "hermes-agent")))
    parser.add_argument("--device", choices=("off", "ask", "always"),
                        default=env.get("HERMES_REMOTE_DEVICE", "off"),
                        help="let the remote agent act on this computer (default: off)")
    args = parser.parse_args(argv)
    if not args.connection_id:
        parser.error("connection id is required (config file or --connection-id)")
    logging.basicConfig(level=logging.DEBUG if env.get("HERMES_REMOTE_DEBUG") else logging.WARNING,
                        format="%(asctime)s %(name)s %(message)s", stream=sys.stderr)
    target = _target(args)
    from . import check, proxy  # imported late: they need `websockets`

    if args.command == "check":
        return asyncio.run(check.run(target))
    try:
        asyncio.run(proxy.run(target))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
