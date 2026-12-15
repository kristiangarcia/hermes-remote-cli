"""Let the remote agent act on this computer (``device="user"``), strictly opt-in.

The Hermes gateway lets any authenticated client declare "the user's computer" and then sends it
``device.authorize`` / ``device.exec`` / ``device.cancel`` / ``device.release`` requests when the
agent uses a tool with ``device="user"``. Hermes Desktop implements the client side; this module is a
small, auditable implementation of it for terminal use.

Safety model (this is remote command execution, so it is conservative):
- Disabled unless ``HERMES_REMOTE_DEVICE`` is ``ask`` or ``always``.
- ``ask`` shows a native dialog with the exact command for every action (Allow once / Allow for this
  chat / Deny). Without a dialog tool the request is denied.
- ``always`` grants without asking. Use it only for agents and servers you fully trust.
- ``device.exec`` runs only under a grant this module issued itself.
- Every decision and execution is appended to an audit log.
"""
from __future__ import annotations

import asyncio
import json
import os
import platform
import secrets
import shutil
import signal
import socket
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

MAX_OUTPUT_CHARS = 200_000
CONSENT_TIMEOUT_S = 120

Confirm = Callable[[str, str, str], Awaitable[str]]  # (tool, summary, detail) -> once|session|deny


def state_dir() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "hermes-remote"


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "hermes-remote"


def device_id() -> str:
    """Stable per-install id (the gateway echoes it back on every request)."""
    path = config_dir() / "device_id"
    try:
        return path.read_text().strip()
    except OSError:
        value = uuid.uuid4().hex
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value + "\n")
        return value


def describe(mode: str, connection_id: str, cwd: Optional[str] = None) -> dict[str, Any]:
    """The ``UserDeviceDescriptor`` declared to the gateway."""
    system = platform.system()
    if system not in ("Darwin", "Linux"):
        raise RuntimeError(f"device bridge is not supported on {system}")
    home = str(Path.home())
    shell = shutil.which("bash") or "/bin/bash"
    version = f"macOS {platform.mac_ver()[0]}" if system == "Darwin" else f"Linux {platform.release()}"
    return {
        "device_id": device_id(), "mode": mode, "os": "macos" if system == "Darwin" else "linux",
        "os_version": version, "arch": platform.machine(), "hostname": socket.gethostname(),
        "username": os.environ.get("USER", "user"), "home": home, "shell": f"bash ({shell})",
        "shell_available": True, "cwd": cwd or home, "temp_dir": "/tmp", "computer_use": False,
        "app_version": "hermes-remote", "off_profiles": [], "connection_id": connection_id,
    }


async def native_confirm(tool: str, summary: str, detail: str) -> str:
    """Ask the user with a native dialog. macOS only; anything else denies."""
    if sys.platform != "darwin" or not shutil.which("osascript"):
        return "deny"
    text = f"The remote agent wants to act on this computer.\n\n{summary}\n\n{detail[:1500]}"
    script = ("on run argv\n"
              f"display dialog (item 1 of argv) with title \"hermes-remote: {tool}\" "
              "buttons {\"Deny\", \"Allow once\", \"Allow for this chat\"} default button \"Deny\" "
              f"with icon caution giving up after {CONSENT_TIMEOUT_S}\nend run")
    proc = await asyncio.create_subprocess_exec(
        "osascript", "-e", script, text, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out, _ = await proc.communicate()
    answer = out.decode(errors="replace")
    if "gave up:true" in answer:
        return "deny"
    if "Allow for this chat" in answer:
        return "session"
    if "Allow once" in answer:
        return "once"
    return "deny"


class DeviceBridge:
    """Answers the gateway's ``device.*`` server requests for one connection."""

    def __init__(self, descriptor: dict[str, Any], confirm: Confirm = native_confirm,
                 audit_path: Optional[Path] = None) -> None:
        self.descriptor = descriptor
        self.mode = descriptor["mode"]
        self._confirm = confirm
        self._audit_path = audit_path if audit_path is not None else state_dir() / "device.log"
        self._grants: dict[str, str] = {}          # grant -> session_id
        self._session_grant: dict[str, str] = {}   # session_id -> grant (Allow for this chat)
        self._procs: dict[str, asyncio.subprocess.Process] = {}

    # -- audit ---------------------------------------------------------------------------
    def _audit(self, event: str, **fields: Any) -> None:
        try:
            self._audit_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._audit_path, "a") as handle:
                handle.write(json.dumps({"ts": int(time.time()), "event": event, **fields}) + "\n")
        except OSError:
            pass

    # -- dispatch ------------------------------------------------------------------------
    async def handle(self, request: dict[str, Any]) -> dict[str, Any]:
        """A JSON-RPC response for one ``device.*`` request."""
        params = request.get("params") or {}
        method = request.get("method", "")
        if params.get("device_id") != self.descriptor["device_id"]:
            return self._error(request, 4404, "another install owns this device")
        handler = {"device.authorize": self._authorize, "device.exec": self._exec,
                   "device.cancel": self._cancel, "device.release": self._release}.get(method)
        if handler is None:
            return self._error(request, -32601, f"unsupported: {method}")
        try:
            result = await handler(params)
        except Exception as exc:  # never crash the proxy on a bad request
            self._audit("error", method=method, error=str(exc)[:300])
            return self._error(request, -32603, "device error")
        return {"jsonrpc": "2.0", "id": request["id"], "result": result}

    @staticmethod
    def _error(request: dict[str, Any], code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request.get("id"), "error": {"code": code, "message": message}}

    # -- handlers ------------------------------------------------------------------------
    async def _authorize(self, params: dict[str, Any]) -> dict[str, Any]:
        session = str(params.get("session_id", ""))
        tool = str(params.get("tool", ""))
        if session in self._session_grant:
            self._audit("authorize", session=session, tool=tool, decision="session-grant-reused",
                        detail=str(params.get("detail") or params.get("summary", ""))[:2000])
            return {"grant": self._session_grant[session], "scope": "session"}
        if self.mode == "always":
            decision = "session"
        else:
            decision = await self._confirm(tool, str(params.get("summary", "")), str(params.get("detail") or ""))
        self._audit("authorize", session=session, tool=tool, decision=decision, mode=self.mode,
                    detail=str(params.get("detail") or params.get("summary", ""))[:2000])
        if decision == "deny":
            return {"denied": True, "reason": "denied by the user on this computer"}
        grant = secrets.token_urlsafe(16)
        self._grants[grant] = session
        if decision == "session":
            self._session_grant[session] = grant
        return {"grant": grant, "scope": "session" if decision == "session" else "once", "expires_in_s": 3600}

    async def _exec(self, params: dict[str, Any]) -> dict[str, Any]:
        grant = params.get("grant", "")
        if grant not in self._grants:
            self._audit("exec", decision="refused-no-grant")
            return {"output": "refused: no grant issued by this computer", "exit_code": 126}
        exec_id = str(params["exec_id"])
        argv = ["bash", "-lc" if params.get("login") else "-c", params["command"]]
        cwd = params.get("cwd") or self.descriptor["cwd"]
        if not os.path.isdir(cwd):
            cwd = self.descriptor["home"]
        timeout = int(params.get("timeout_s") or 180)
        stdin = params.get("stdin")
        self._audit("exec", exec_id=exec_id, cwd=cwd, command=params["command"][:2000])
        proc = await asyncio.create_subprocess_exec(
            *argv, cwd=cwd, stdin=asyncio.subprocess.PIPE if stdin is not None else asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, start_new_session=True)
        self._procs[exec_id] = proc
        try:
            out, _ = await asyncio.wait_for(
                proc.communicate(stdin.encode() if stdin is not None else None), timeout)
            code = proc.returncode
        except asyncio.TimeoutError:
            self._kill(proc)
            out, _ = await proc.communicate()
            code = 124
        finally:
            self._procs.pop(exec_id, None)
        text = out.decode(errors="replace")
        truncated = len(text) > MAX_OUTPUT_CHARS
        self._audit("exec-done", exec_id=exec_id, exit_code=code, truncated=truncated)
        return {"output": text[-MAX_OUTPUT_CHARS:], "exit_code": code if code is not None else -1,
                "truncated": truncated}

    async def _cancel(self, params: dict[str, Any]) -> dict[str, Any]:
        proc = self._procs.get(str(params.get("exec_id", "")))
        if proc is None:
            return {"cancelled": False}
        self._kill(proc)
        return {"cancelled": True}

    async def _release(self, params: dict[str, Any]) -> dict[str, Any]:
        grant = params.get("grant", "")
        if grant in self._grants and grant not in self._session_grant.values():
            del self._grants[grant]
        return {"released": True}

    @staticmethod
    def _kill(proc: asyncio.subprocess.Process) -> None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass

    def shutdown(self) -> None:
        """Kill anything still running and forget all grants (connection closed)."""
        for proc in list(self._procs.values()):
            self._kill(proc)
        self._grants.clear()
        self._session_grant.clear()
