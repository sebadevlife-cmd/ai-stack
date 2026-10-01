"""Module C - Tailscale, firewall and QR access (remote, but only via VPN).

Design notes
------------
* Inbound firewall rules are scoped to the Tailscale CGNAT range (100.64.0.0/10)
  so the DeepSeek / Hermes ports are NEVER exposed to the LAN or the internet.
* Firewall manipulation needs admin rights. We try in-process first; if that
  fails we re-run the exact same guarded script elevated via a UAC prompt.
* Everything is idempotent: fixed rule display-names, fixed file names.
"""
from __future__ import annotations

import logging
import re
import time
import webbrowser
from pathlib import Path
from typing import Callable

import config
from core import process
from installer import StepResult, winget_install, _report  # noqa: PLC2701 - shared helper

log = logging.getLogger("aistack.network")

ProgressFn = Callable[[str], None]

_TAILSCALE_IP_RE = re.compile(r"^100\.\d{1,3}\.\d{1,3}\.\d{1,3}$")
_LOGIN_URL_RE = re.compile(r"https://login\.tailscale\.com/[^\s\"']+")

_FIREWALL_PS1 = config.DATA_DIR / "fix-firewall.ps1"


# ---------------------------------------------------------------------------
# Tailscale
# ---------------------------------------------------------------------------

def get_tailscale_ip() -> str | None:
    """Return the machine's 100.x.y.z address, or None."""
    if process.which("tailscale") is None:
        return None
    r = process.run(["tailscale", "ip", "-4"], timeout=20)
    if not r.ok:
        return None
    for line in (r.stdout or "").splitlines():
        line = line.strip()
        if _TAILSCALE_IP_RE.match(line):
            return line
    return None


def ensure_tailscale(progress: ProgressFn | None = None) -> StepResult:
    """Install Tailscale if needed, trigger login and wait for the 100.x IP."""
    if process.which("tailscale") is None:
        res = winget_install(config.TAILSCALE_WINGET_ID, progress)
        if not res.ok:
            return res
        process.refresh_path()
        if process.which("tailscale") is None:
            return StepResult(False, "Tailscale installed but not on PATH",
                              "Log off / log on once, then press Retry.")

    ip = get_tailscale_ip()
    if ip:
        return StepResult(True, f"Tailscale connected ({ip})")

    # Not authenticated: `tailscale login` prints a login URL, then blocks.
    # We run it with a short timeout purely to harvest the URL.
    _report(progress, "Tailscale: requesting login URL ...")
    r = process.run(["tailscale", "login"], timeout=25)
    match = _LOGIN_URL_RE.search((r.stdout or "") + " " + (r.stderr or ""))
    if match:
        url = match.group(0)
        _report(progress, f"Tailscale: opening login page -> {url}")
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001 - browser launch is best-effort
            log.exception("could not open browser for tailscale login")
    else:
        _report(progress, "Tailscale: no login URL captured; continuing to poll")

    # The user completes auth in the browser; poll for the IP meanwhile.
    for _ in range(90):  # up to ~3 minutes
        time.sleep(2)
        ip = get_tailscale_ip()
        if ip:
            _report(progress, f"Tailscale: authenticated ({ip})")
            return StepResult(True, f"Tailscale authenticated ({ip})")

    return StepResult(
        False, "Tailscale authentication pending",
        "Finish the browser login, then press Retry.",
    )


# ---------------------------------------------------------------------------
# Firewall (Tailscale-scoped, idempotent, self-elevating)
# ---------------------------------------------------------------------------

def _rule_pairs() -> list[tuple[str, int]]:
    return [
        (config.FIREWALL_RULE_DSH, config.DSH_PORT),
        (config.FIREWALL_RULE_HERMES, config.HERMES_PORT),
    ]


def _build_firewall_script() -> str:
    """Guarded PowerShell: create each rule only when it does not exist yet."""
    lines = [
        "$rules = @(",
    ]
    for name, port in _rule_pairs():
        safe_name = name.replace("'", "''")
        lines.append(f"  @{{ Name = '{safe_name}'; Port = {port} }},")
    lines += [
        ")",
        "foreach ($r in $rules) {",
        "  if (-not (Get-NetFirewallRule -DisplayName $r.Name -ErrorAction SilentlyContinue)) {",
        "    New-NetFirewallRule -DisplayName $r.Name -Direction Inbound -Action Allow `",
        f"      -Protocol TCP -LocalPort $r.Port -RemoteAddress {config.TAILSCALE_CGNAT} "
        "-Profile Any | Out-Null",
        "  }",
        "}",
    ]
    return "\n".join(lines)


def firewall_rules_exist() -> bool:
    names = [name for name, _port in _rule_pairs()]
    ps = (
        "$names = @(" + ", ".join(f"'{n.replace(chr(39), chr(39)*2)}'" for n in names) + "); "
        "(Get-NetFirewallRule -DisplayName $names -ErrorAction SilentlyContinue "
        "| Measure-Object).Count"
    )
    r = process.run_ps(ps, timeout=60)
    try:
        return r.ok and int(r.stdout.strip()) >= len(names)
    except ValueError:
        return False


def ensure_firewall_rules(progress: ProgressFn | None = None,
                          allow_elevate: bool = True) -> StepResult:
    """Open DSH/Hermes ports for the Tailscale network only (idempotent)."""
    if firewall_rules_exist():
        return StepResult(True, "Firewall rules already present (Tailscale-only)")

    script = _build_firewall_script()
    _report(progress, "Firewall: creating Tailscale-scoped inbound rules ...")
    r = process.run_ps(script, timeout=120)

    if firewall_rules_exist():
        return StepResult(True, "Firewall rules created (Tailscale-only)")

    # Rules are still missing - most likely 'access denied'. Re-run the exact
    # same guarded script elevated (UAC prompt).
    if allow_elevate:
        _report(progress, "Firewall: elevation required - accepting the UAC prompt ...")
        try:
            _FIREWALL_PS1.write_text(script, encoding="utf-8")
            ps = (
                "Start-Process -FilePath 'powershell.exe' -Verb RunAs -Wait "
                f"-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass',"
                f"'-WindowStyle','Hidden','-File','{_FIREWALL_PS1}'"
            )
            elev = process.run_ps(ps, timeout=300)
            if elev.ok and firewall_rules_exist():
                return StepResult(True, "Firewall rules created via UAC (Tailscale-only)")
            return StepResult(
                False, "Firewall rules could not be created",
                f"elevated run: {elev.outline()} - script kept at {_FIREWALL_PS1}",
            )
        except OSError as exc:
            return StepResult(False, "Firewall elevation failed", repr(exc))

    return StepResult(False, "Firewall rules could not be created", r.outline())


# ---------------------------------------------------------------------------
# QR codes + URLs
# ---------------------------------------------------------------------------

def remote_urls() -> dict:
    """URLs shown/opened by the dashboard: Tailscale IP when available."""
    ip = get_tailscale_ip()
    host = ip or "127.0.0.1"
    return {
        "ip": ip,
        "dsh": f"http://{host}:{config.DSH_PORT}",
        "hermes": f"http://{host}:{config.HERMES_PORT}",
    }


def generate_qr_codes(progress: ProgressFn | None = None) -> dict:
    """Render the two access QR codes into %LOCALAPPDATA%/AI-Stack/qr."""
    urls = remote_urls()
    out = {"ok": False, "ip": urls["ip"], "urls": urls, "files": {}}
    try:
        import qrcode  # lazy so a missing optional dep never breaks startup
    except ImportError:
        out["error"] = "python 'qrcode' package missing (pip install 'qrcode[pil]')"
        return out

    try:
        for key in ("dsh", "hermes"):
            img = qrcode.make(urls[key])
            path = config.QR_DIR / f"{key}_qr.png"
            img.save(str(path))
            out["files"][key] = path
        out["ok"] = True
        _report(progress, f"QR codes regenerated ({urls['dsh']} / {urls['hermes']})")
    except Exception as exc:  # noqa: BLE001 - QR is cosmetic, never fatal
        out["error"] = repr(exc)
        log.exception("QR generation failed")
    return out
