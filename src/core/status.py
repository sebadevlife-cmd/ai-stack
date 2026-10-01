"""Health probes used by the dashboard (Module E) and the orchestrator.

Each check returns a :class:`ServiceStatus` and never raises.
"""
from __future__ import annotations

import re

import config
from core import process

_TAILSCALE_IP_RE = re.compile(r"^100\.\d{1,3}\.\d{1,3}\.\d{1,3}$")


class ServiceStatus:
    """Snapshot of one service's health, rendered as a red/green dot in the UI."""

    __slots__ = ("key", "label", "ok", "detail")

    def __init__(self, key: str, label: str, ok: bool, detail: str) -> None:
        self.key = key
        self.label = label
        self.ok = ok
        self.detail = detail

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"ServiceStatus({self.key!r}, ok={self.ok}, detail={self.detail!r})"


def check_ollama() -> ServiceStatus:
    label = "Ollama + nanbeige"
    if not process.is_port_open(config.OLLAMA_HOST, config.OLLAMA_PORT):
        return ServiceStatus("ollama", label, False, "stopped (port 11434 closed)")

    ok, data = process.http_get_json(f"{config.OLLAMA_BASE_URL}/api/tags")
    if not ok or not isinstance(data, dict):
        return ServiceStatus("ollama", label, False, f"API error: {data}")

    names = [str(m.get("name", "")) for m in data.get("models", [])]
    has_model = any(n.split(":")[0] == config.NANBEIGE_MODEL for n in names)
    if has_model:
        return ServiceStatus("ollama", label, True,
                             f"running · {config.NANBEIGE_MODEL} ready")
    return ServiceStatus("ollama", label, False,
                         f"running · {config.NANBEIGE_MODEL} NOT installed")


def check_dsh() -> ServiceStatus:
    label = f"DeepSeek Harness ({config.DSH_PORT})"
    if process.is_port_open("127.0.0.1", config.DSH_PORT, timeout=2.0):
        return ServiceStatus("dsh", label, True, f"listening on :{config.DSH_PORT}")
    return ServiceStatus("dsh", label, False, "stopped")


def hermes_configured() -> bool:
    return bool(config.HERMES_REPO_URL or config.HERMES_PIP_PACKAGE)


def check_hermes() -> ServiceStatus:
    label = f"Hermes ({config.HERMES_PORT})"
    if not hermes_configured():
        return ServiceStatus(
            "hermes", label, False,
            "not configured - set HERMES_REPO_URL or HERMES_PIP_PACKAGE "
            f"in {config.OVERRIDE_FILE}",
        )
    if process.is_port_open("127.0.0.1", config.HERMES_PORT, timeout=2.0):
        return ServiceStatus("hermes", label, True,
                             f"listening on :{config.HERMES_PORT}")
    return ServiceStatus("hermes", label, False, "stopped")


def check_tailscale() -> ServiceStatus:
    label = "Tailscale VPN"
    if process.which("tailscale") is None:
        return ServiceStatus("tailscale", label, False, "not installed")
    r = process.run(["tailscale", "ip", "-4"], timeout=20)
    if not r.ok:
        return ServiceStatus("tailscale", label, False, "not running / logged out")
    for line in (r.stdout or "").splitlines():
        line = line.strip()
        if _TAILSCALE_IP_RE.match(line):
            return ServiceStatus("tailscale", label, True, line)
    return ServiceStatus("tailscale", label, False, "no 100.x.y.z address yet")


def snapshot() -> dict:
    """Probe every service once. Blocking (~seconds) - call from a worker thread."""
    checks = (check_ollama, check_dsh, check_hermes, check_tailscale)
    result: dict[str, ServiceStatus] = {}
    for fn in checks:
        try:
            status = fn()
        except Exception as exc:  # noqa: BLE001 - probes must never raise
            status = ServiceStatus(fn.__name__.removeprefix("check_"), "service",
                                   False, f"probe error: {exc!r}")
        result[status.key] = status
    return result
