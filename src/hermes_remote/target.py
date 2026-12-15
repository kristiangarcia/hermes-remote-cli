"""Where and as whom to connect."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Target:
    """A remote gateway connection and the agent to enter on it."""

    connection_id: str
    agent: str
    hermes_src: Path
    host: Optional[str] = None  # overrides the host of the saved connection URL
    device: str = "off"  # let the remote agent act on this computer: off | ask | always
