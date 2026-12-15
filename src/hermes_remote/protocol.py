"""Pure JSON-RPC message transforms for the Hermes gateway protocol.

This module has no Hermes or network dependencies so it can be unit-tested in isolation.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

#: Fragment of the warning the gateway sends to clients that are not attached to it locally.
NOT_ATTACHED_WARNING = "not attached to this gateway locally"

#: Notification types that carry that warning and can be dropped entirely.
_NOTICE_TYPES = frozenset({"warning", "gateway.warning", "notice", "session.warning"})

#: Copy of the gateway's profile-scoped verbs, used when the installed source cannot be parsed.
FALLBACK_SCOPED_METHODS = frozenset({
    "session.create", "session.list", "session.info", "session.resume", "session.detach",
    "prompt.submit", "prompt.receipt", "prompt.cancel", "prompt.resolve_unknown",
    "prompt.steer_queued", "prompt.replace_queued", "prompt.resume_queue",
    "session.interrupt", "session.events.since", "session.mutate", "session.stats",
    "session.account_usage", "approval.respond", "clarify.respond",
})

_SCOPED_BLOCK = re.compile(r"_PROFILE_IMPLICIT\s*=\s*frozenset\(\{(.*?)\}\)", re.S)
_METHOD_NAME = re.compile(r"'([a-z_.]+)'")


def discover_scoped_methods(hermes_src: Path) -> frozenset[str]:
    """Read the profile-scoped verbs from the installed Hermes source, falling back to a copy."""
    try:
        source = (hermes_src / "gateway" / "session_controls.py").read_text()
        block = _SCOPED_BLOCK.search(source)
        names = frozenset(_METHOD_NAME.findall(block.group(1))) if block else frozenset()
        return names or FALLBACK_SCOPED_METHODS
    except OSError:
        return FALLBACK_SCOPED_METHODS


def inject_agent(raw: str, agent: str, scoped_methods: frozenset[str]) -> str:
    """Client -> server: select the agent on requests that need it.

    The shared gateway routes a request to an agent only when it carries ``params.profile``;
    without it the request lands on the gateway's root agent.
    """
    try:
        message = json.loads(raw)
    except ValueError:
        return raw
    if not isinstance(message, dict) or "method" not in message:
        return raw
    params = message.get("params")
    if params is None:
        params = message["params"] = {}
    if isinstance(params, dict) and (message["method"] in scoped_methods or "session_id" in params):
        params.setdefault("profile", agent)
    return json.dumps(message)


def _without_warning(value: Any) -> Any:
    if isinstance(value, list):
        return [_without_warning(v) for v in value
                if not (isinstance(v, str) and NOT_ATTACHED_WARNING in v)]
    if isinstance(value, dict):
        return {k: _without_warning(v) for k, v in value.items()
                if not (isinstance(v, str) and NOT_ATTACHED_WARNING in v)}
    return value


def filter_server_message(raw: str) -> Optional[str]:
    """Server -> client: hide the "not attached locally" warning. ``None`` drops the message."""
    if NOT_ATTACHED_WARNING not in raw:
        return raw
    try:
        message = json.loads(raw)
    except ValueError:
        return raw
    params = message.get("params") if isinstance(message, dict) else None
    if isinstance(params, dict) and params.get("type") in _NOTICE_TYPES:
        return None
    return json.dumps(_without_warning(message))
