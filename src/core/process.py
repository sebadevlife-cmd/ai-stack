"""Hardened subprocess / network helpers.

Every external command (winget, ollama, tailscale, npx, git, ...) goes through
:func:`run` / :func:`run_ps` so a failure never crashes the app: callers always
receive a :class:`CommandResult` and can surface the error in the dashboard.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Iterable

log = logging.getLogger("aistack.process")

USER_AGENT = "AI-Stack/1.0 (+local orchestrator)"

# --- Windows process creation flags ---------------------------------------
CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
BACKGROUND_FLAGS = CREATE_NO_WINDOW | DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP


@dataclass
class CommandResult:
    """Uniform outcome of an external command (never raises)."""

    ok: bool
    code: int | None = None
    stdout: str = ""
    stderr: str = ""
    error: str | None = None  # python-level exception, if any

    def outline(self) -> str:
        parts = [f"exit={self.code}"]
        if self.stdout.strip():
            parts.append(f"out: {self.stdout.strip()[:400]}")
        if self.stderr.strip():
            parts.append(f"err: {self.stderr.strip()[:400]}")
        if self.error:
            parts.append(f"exception: {self.error}")
        return " | ".join(parts)


# --- command execution ------------------------------------------------------


def run(cmd: Iterable[str], timeout: float = 300, cwd: str | None = None,
        env: dict | None = None) -> CommandResult:
    """Run a command with no console window; capture output; never raise."""
    try:
        proc = subprocess.run(
            list(cmd),
            cwd=cwd,
            env=env,
            timeout=timeout,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=CREATE_NO_WINDOW,
        )
        return CommandResult(
            proc.returncode == 0, proc.returncode, proc.stdout or "", proc.stderr or ""
        )
    except subprocess.TimeoutExpired:
        return CommandResult(False, None, error=f"timeout after {timeout:.0f}s: {cmd[0]}")
    except FileNotFoundError:
        return CommandResult(False, None, error=f"command not found: {cmd[0]}")
    except Exception as exc:  # noqa: BLE001 - last line of defence for the UI
        return CommandResult(False, None, error=repr(exc))


def run_ps(script: str, timeout: float = 300) -> CommandResult:
    """Run a PowerShell snippet (bypassing execution policy, hidden window)."""
    cmd = [
        "powershell", "-NoProfile", "-NonInteractive",
        "-ExecutionPolicy", "Bypass", "-Command", script,
    ]
    return run(cmd, timeout=timeout)


def spawn_background(cmd: Iterable[str], cwd: str | None = None,
                     log_path: str | None = None, env: dict | None = None) -> bool:
    """Start a fully detached process (no console window), logging to *log_path*."""
    try:
        stdout = stderr = subprocess.DEVNULL
        handle = None
        if log_path:
            handle = open(log_path, "ab")  # noqa: SIM115 - inherited by the child
            stdout = stderr = handle
        subprocess.Popen(
            list(cmd),
            cwd=cwd,
            env=env,
            stdout=stdout,
            stderr=stderr,
            creationflags=BACKGROUND_FLAGS,
            close_fds=True,
        )
        if handle:
            # The child keeps its own inherited OS handle; closing ours is safe.
            handle.close()
        return True
    except Exception as exc:  # noqa: BLE001
        log.error("spawn_background(%s) failed: %r", cmd, exc)
        return False


def which(binary: str) -> str | None:
    """Locate an executable (PATH of this process)."""
    try:
        return shutil.which(binary)
    except Exception:  # noqa: BLE001
        return None


def refresh_path() -> None:
    """Reload PATH from the registry (machine + user) into this process.

    Required after ``winget install``: the installer updates the registry but
    our already-running process keeps a stale environment otherwise.
    """
    try:
        import winreg  # type: ignore[import-not-found]

        parts: list[str] = []
        sources = (
            (winreg.HKEY_LOCAL_MACHINE,
             r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
            (winreg.HKEY_CURRENT_USER, "Environment"),
        )
        for root, subkey in sources:
            try:
                with winreg.OpenKey(root, subkey) as key:
                    parts.append(winreg.QueryValueEx(key, "Path")[0])
            except OSError:
                continue
        if parts:
            os.environ["PATH"] = os.pathsep.join(parts) + os.pathsep + os.environ.get("PATH", "")
    except ImportError:
        pass  # non-Windows dev machine - nothing to refresh


# --- TCP / HTTP probes ------------------------------------------------------


def is_port_open(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def wait_for_port(host: str, port: int, timeout_s: float,
                  poll_s: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if is_port_open(host, port, timeout=poll_s):
            return True
        time.sleep(poll_s)
    return is_port_open(host, port, timeout=poll_s)


def http_get_json(url: str, timeout: float = 5.0) -> tuple[bool, Any]:
    """GET a URL and parse JSON. Returns (False, error-text) on any failure."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return True, json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError,
            ValueError) as exc:
        return False, str(exc)


def http_post_json(url: str, payload: dict, timeout: float = 300.0) -> tuple[bool, Any]:
    """POST JSON to a URL. Returns (False, error-text) on any failure."""
    try:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return True, json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError,
            ValueError) as exc:
        return False, str(exc)
