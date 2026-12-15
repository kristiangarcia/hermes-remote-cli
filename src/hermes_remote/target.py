"""Where and as whom to connect."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Target:
    """A remote gateway connection and the agent to enter on it."""

    connection_id: str
    host: str
    agent: str
    hermes_src: Path
