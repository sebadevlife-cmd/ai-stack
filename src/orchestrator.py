"""Module D - lifecycle orchestration of the whole stack.

Responsibilities:
  * start/stop each service in the right order (Ollama -> model -> DSH -> Hermes)
  * write the hidden autostart scripts into shell:startup (idempotent)
  * run the full provisioning pipeline used by the installer / "Repair" button

All functions never raise; they return :class:`installer.StepResult` objects.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import config
from core import process
from installer import (
    StepResult,
    ensure_hermes,
    ensure_nanbeige,
    ensure_nodejs,
    ensure_ollama,
    ensure_pnpm,
    hermes_configured,
    inject_dsh_provider,
    warm_nanbeige,
)

log = logging.getLogger("aistack.orchestrator")

ProgressFn = Callable[[str], None]


def _report(progress: ProgressFn | None, text: str) -> None:
    log.info(text)
    if progress:
        try:
            progress(text)
        except Exception:  # noqa: BLE001
            pass


def _entrypoint() -> str:
    """Quoted command that launches this application (frozen or from source)."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    return f'"{sys.executable}" "{Path(__file__).with_name("main.py")}"'


# ---------------------------------------------------------------------------
# Individual service control
# ---------------------------------------------------------------------------

def start_ollama(progress: ProgressFn | None = None) -> StepResult:
    if process.is_port_open(config.OLLAMA_HOST, config.OLLAMA_PORT):
        return StepResult(True, "Ollama already running")
    _report(progress, "Starting ollama serve ...")
    if not process.spawn_background(["ollama", "serve"],
                                    log_path=str(config.LOG_DIR / "ollama.log")):
        return StepResult(False, "Could not spawn 'ollama serve'")
    if process.wait_for_port(config.OLLAMA_HOST, config.OLLAMA_PORT, timeout_s=60):
        return StepResult(True, "Ollama started")
    return StepResult(False, "Ollama did not open port 11434 in time",
                      f"See {config.LOG_DIR / 'ollama.log'}")


def start_dsh(progress: ProgressFn | None = None) -> StepResult:
    """Run DeepSeek Harness web UI in the background on its port."""
    if process.is_port_open("127.0.0.1", config.DSH_PORT):
        return StepResult(True, f"DeepSeek Harness already running on :{config.DSH_PORT}")

    ensure_nodejs(progress)  # best effort - npx needs node
    inject_dsh_provider(progress)

    if process.which("dsh"):
        cmd = ["dsh", "web"]
    else:
        # --yes avoids the interactive npx download prompt (which would hang
        # forever in a hidden window on first run).
        cmd = ["cmd", "/c", "npx", "--yes", config.DSH_NPM_PACKAGE, "web"]

    env = {**os.environ, **config.DSH_ENV_VARS}
    _report(progress, f"Starting DeepSeek Harness: {' '.join(cmd[:3])} ...")
    if not process.spawn_background(cmd, cwd=str(config.DATA_DIR),
                                    log_path=str(config.LOG_DIR / "dsh.log"), env=env):
        return StepResult(False, "Could not spawn DeepSeek Harness")

    if process.wait_for_port("127.0.0.1", config.DSH_PORT,
                             timeout_s=config.DSH_START_TIMEOUT_S):
        return StepResult(True, f"DeepSeek Harness listening on :{config.DSH_PORT}")
    return StepResult(
        False, "DeepSeek Harness did not open its port in time",
        f"First npx run downloads the package - retry once. Log: {config.LOG_DIR / 'dsh.log'}",
    )


def hermes_start_cmd() -> list:
    """Resolve the Hermes launch command (configurable, with sane defaults)."""
    if config.HERMES_START_CMD:
        return list(config.HERMES_START_CMD)
    if config.HERMES_PIP_PACKAGE:
        return ["python", "-m", config.HERMES_PIP_PACKAGE]
    if (config.HERMES_DIR / "package.json").exists():
        return ["cmd", "/c", "npm", "run", "start", "--", "--port", str(config.HERMES_PORT)]
    return [
        "python", "-m", "uvicorn", "app.main:app",
        "--host", "0.0.0.0", "--port", str(config.HERMES_PORT),
    ]


def start_hermes(progress: ProgressFn | None = None) -> StepResult:
    if not hermes_configured():
        return StepResult(
            False, "Hermes is not configured",
            "Set HERMES_REPO_URL or HERMES_PIP_PACKAGE in "
            f"{config.OVERRIDE_FILE} and press Retry.",
        )
    if process.is_port_open("127.0.0.1", config.HERMES_PORT):
        return StepResult(True, f"Hermes already running on :{config.HERMES_PORT}")

    prep = ensure_hermes(progress)
    if not prep.ok:
        return prep

    cmd = hermes_start_cmd()
    env = {**os.environ, **config.HERMES_ENV}
    _report(progress, f"Starting Hermes: {' '.join(cmd)} ...")
    if not process.spawn_background(cmd, cwd=str(config.HERMES_DIR),
                                    log_path=str(config.LOG_DIR / "hermes.log"), env=env):
        return StepResult(False, "Could not spawn Hermes")

    if process.wait_for_port("127.0.0.1", config.HERMES_PORT,
                             timeout_s=config.HERMES_START_TIMEOUT_S):
        return StepResult(True, f"Hermes listening on :{config.HERMES_PORT}")
    return StepResult(False, "Hermes did not open its port in time",
                      f"See {config.LOG_DIR / 'hermes.log'}")


def stop_port_listener(port: int, progress: ProgressFn | None = None) -> StepResult:
    """Force-stop whatever process is LISTENing on *port* (restart button)."""
    ps = (
        f"$conns = Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction "
        "SilentlyContinue; "
        "if ($conns) { $conns | Select-Object -ExpandProperty OwningProcess -Unique "
        "| ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue } }"
    )
    r = process.run_ps(ps, timeout=60)
    time.sleep(1)
    still = process.is_port_open("127.0.0.1", port)
    return StepResult(
        not still,
        f"port {port} cleared" if not still else f"could not stop listener on :{port}",
        "" if not still else r.outline(),
    )


# ---------------------------------------------------------------------------
# Module D - autostart at login (hidden, idempotent)
# ---------------------------------------------------------------------------

_BAT_TEMPLATE = """@echo off
rem Auto-generated by AI-Stack - safe to regenerate (fixed file name).
rem 1) bring the stack up sequentially (headless), 2) open the dashboard.
{entry} --startup >> "%LOCALAPPDATA%\\AI-Stack\\logs\\startup.log" 2>&1
start "" {entry}
"""

_VBS_TEMPLATE = (
    "' Auto-generated by AI-Stack - runs the startup bat fully hidden.\n"
    "CreateObject(\"WScript.Shell\").Run \"\"\"{bat}\"\"\", 0, False\n"
)


def _vbs_quote(path: Path) -> str:
    """Escape a path for embedding inside a VBScript string literal."""
    return str(path).replace('"', '""')


def ensure_autostart(progress: ProgressFn | None = None) -> StepResult:
    """Write the .bat + hidden .vbs launcher into shell:startup (idempotent)."""
    try:
        config.STARTUP_DIR.mkdir(parents=True, exist_ok=True)
        bat = config.STARTUP_DIR / config.STARTUP_BAT_NAME
        vbs = config.STARTUP_DIR / config.STARTUP_VBS_NAME

        entry = _entrypoint()
        bat.write_text(_BAT_TEMPLATE.format(entry=entry), encoding="utf-8")
        vbs.write_text(_VBS_TEMPLATE.format(bat=_vbs_quote(bat)), encoding="utf-8")
        _report(progress, f"Autostart installed: {vbs}")
        return StepResult(True, "Autostart installed (hidden at login)",
                          str(vbs))
    except OSError as exc:
        return StepResult(False, "Could not write autostart scripts", repr(exc))


def remove_autostart(progress: ProgressFn | None = None) -> StepResult:
    for name in (config.STARTUP_BAT_NAME, config.STARTUP_VBS_NAME):
        (config.STARTUP_DIR / name).unlink(missing_ok=True)
    _report(progress, "Autostart removed")
    return StepResult(True, "Autostart removed")


# ---------------------------------------------------------------------------
# Sequences
# ---------------------------------------------------------------------------

def startup_sequence(progress: ProgressFn | None = None) -> dict:
    """Bring the full stack up in order (used at login and by the dashboard)."""
    steps: list[tuple[str, ProgressFn | None, Callable]] = [
        ("ollama", progress, start_ollama),
        ("model", progress, lambda p: warm_nanbeige(p)),
        ("dsh", progress, start_dsh),
        ("hermes", progress, start_hermes),
    ]
    results: dict[str, StepResult] = {}
    for key, prog, fn in steps:
        _report(progress, f"--- {key} ---")
        results[key] = fn(prog)
    return results


def full_provision(progress: ProgressFn | None = None) -> dict:
    """Complete installation pipeline (installer / first-run / Repair button).

    Steps declare a prerequisite; a failed prerequisite skips its dependants
    instead of cascading errors.
    """
    import network as net  # local import avoids a cycle at module load

    def _tailnet(p):  # tailscale then firewall then QR, chained
        first = net.ensure_tailscale(p)
        if not first.ok:
            return first
        second = net.ensure_firewall_rules(p)
        net.generate_qr_codes(p)
        return second

    plan: list[tuple[str, str | None, Callable[[ProgressFn | None], StepResult]]] = [
        ("ollama", None, ensure_ollama),
        ("nanbeige", "ollama", ensure_nanbeige),
        ("node", None, ensure_nodejs),
        ("pnpm", "node", ensure_pnpm),
        ("dsh-provider", None, inject_dsh_provider),
        ("hermes-install", None, ensure_hermes),
        ("tailscale+firewall", None, _tailnet),
        ("autostart", None, lambda p: ensure_autostart(p)),
    ]

    results: dict[str, StepResult] = {}
    for key, prereq, fn in plan:
        if prereq and prereq in results and not results[prereq].ok:
            results[key] = StepResult(False, f"skipped - prerequisite '{prereq}' failed")
            continue
        _report(progress, f"=== {key} ===")
        try:
            results[key] = fn(progress)
        except Exception as exc:  # noqa: BLE001 - never kill the pipeline
            results[key] = StepResult(False, f"{key} crashed", repr(exc))
        _report(progress, str(results[key]))

    # Start (or re-check) every service now that installation is done.
    _report(progress, "=== starting services ===")
    for key, res in startup_sequence(progress).items():
        results[f"start:{key}"] = res
        _report(progress, str(res))

    mark_installed(results)
    return results


# ---------------------------------------------------------------------------
# First-run state
# ---------------------------------------------------------------------------

def is_first_run() -> bool:
    return not config.STATE_FILE.exists()


def mark_installed(results: dict) -> None:
    try:
        payload = {
            "installed": True,
            "last_run": datetime.now(timezone.utc).isoformat(),
            "failures": [k for k, r in results.items() if isinstance(r, StepResult) and not r.ok],
        }
        config.STATE_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    except OSError:
        log.exception("could not persist state file")
