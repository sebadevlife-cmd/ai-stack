"""Central configuration for the AI-Stack orchestrator.

Every path, port and external endpoint used by the installer, the network
module and the dashboard lives here so the rest of the code never hardcodes
environment-specific values.

User overrides
--------------
An optional JSON file at ``%LOCALAPPDATA%\\AI-Stack\\config.json`` can override
any key listed in :data:`OVERRIDABLE_KEYS` without touching the source code::

    {
      "HERMES_REPO_URL": "https://github.com/your-org/your-hermes.git",
      "HERMES_PORT": 8123,
      "NANBEIGE_GGUF_FILE": "Nanbeige4-3B-Thinking-2511-Q4_K_M.gguf"
    }
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_NAME = "AI-Stack"
APP_VERSION = "1.0.0"
USER_AGENT = f"{APP_NAME}/{APP_VERSION}"

# ---------------------------------------------------------------------------
# Filesystem layout
# ---------------------------------------------------------------------------
if getattr(sys, "frozen", False):  # running from the PyInstaller bundle
    INSTALL_DIR = Path(sys.executable).resolve().parent
    ASSET_DIR = Path(getattr(sys, "_MEIPASS", INSTALL_DIR)) / "assets"
else:
    INSTALL_DIR = Path(__file__).resolve().parent.parent
    ASSET_DIR = INSTALL_DIR / "assets"

ICON_FILE = ASSET_DIR / "icon.ico"

LOCAL_APP_DATA = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
DATA_DIR = LOCAL_APP_DATA / APP_NAME
LOG_DIR = DATA_DIR / "logs"
QR_DIR = DATA_DIR / "qr"
STATE_FILE = DATA_DIR / "state.json"
OVERRIDE_FILE = DATA_DIR / "config.json"

for _d in (DATA_DIR, LOG_DIR, QR_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Module A - Ollama + nanbeige
# ---------------------------------------------------------------------------
OLLAMA_HOST = "127.0.0.1"
OLLAMA_PORT = 11434
OLLAMA_BASE_URL = f"http://{OLLAMA_HOST}:{OLLAMA_PORT}"
OLLAMA_WINGET_ID = "Ollama.Ollama"

NANBEIGE_MODEL = "nanbeige"
NANBEIGE_HF_REPO = "Edge-Quant/Nanbeige4-3B-Thinking-2511-Q4_K_M-GGUF"
# The exact blob name inside the HF repo (adjust via config.json if upstream
# renames it). Example: "Nanbeige4-3B-Thinking-2511-Q4_K_M.gguf"
NANBEIGE_GGUF_FILE = "Nanbeige4-3B-Thinking-2511-Q4_K_M.gguf"
NANBEIGE_HF_URL = (
    f"https://huggingface.co/{NANBEIGE_HF_REPO}/resolve/main/{NANBEIGE_GGUF_FILE}"
)
MODELFILE_PATH = DATA_DIR / "Modelfile.nanbeige"
MODEL_KEEP_ALIVE = "60m"  # keep the weights pinned in RAM after warm-up

# ---------------------------------------------------------------------------
# Module B - DeepSeek Harness & Hermes
# ---------------------------------------------------------------------------
DSH_PORT = 3080
DSH_BASE_URL = f"http://127.0.0.1:{DSH_PORT}"
DSH_NPM_PACKAGE = "@deepseek-ai/dsh"
DSH_START_TIMEOUT_S = 300  # first `npx` run downloads the package

NODE_WINGET_ID = "OpenJS.NodeJS.LTS"
GIT_WINGET_ID = "Git.Git"

# DeepSeek Harness provider injection. DSH keeps its user data under ~/.dsh
# (see dsh-home-paths). We merge a provider entry into config.json AND make
# sure the credentials file references OLLAMA_API_KEY, mirroring the format
# DSH itself writes (refs: map in .credentials.yaml).
DSH_HOME = Path(os.environ.get("DSH_HOME", Path.home() / ".dsh"))
DSH_CONFIG_FILE = DSH_HOME / "config.json"
DSH_CREDENTIALS_FILE = DSH_HOME / ".credentials.yaml"
DSH_PROVIDER_ID = "local-ollama"

# Environment variables injected into the spawned DSH process. DSH understands
# the OpenAI-compatible variables and has native Ollama support.
DSH_ENV_VARS = {
    "OPENAI_BASE_URL": "http://127.0.0.1:11434/v1",
    "OPENAI_API_KEY": "ollama",
    "OLLAMA_API_KEY": "ollama",
    "OLLAMA_HOST": OLLAMA_BASE_URL.replace("http://", ""),
}

# Hermes multi-agent. There is no single canonical distribution, so both the
# source (git) and the package (pip) are optional - configure ONE of them via
# %LOCALAPPDATA%\AI-Stack\config.json. Leave both empty to disable Hermes.
HERMES_REPO_URL = ""            # e.g. "https://github.com/your-org/hermes.git"
HERMES_PIP_PACKAGE = ""         # e.g. "hermes-agents"
HERMES_PORT = 8000
HERMES_DIR = DATA_DIR / "hermes"
HERMES_START_CMD: list = []     # derived automatically when empty
HERMES_START_TIMEOUT_S = 90
HERMES_ENV = {
    "LLM_PROVIDER": "openai",
    "BASE_URL": "http://127.0.0.1:11434/v1",
    "MODEL_NAME": NANBEIGE_MODEL,
    "PORT": str(HERMES_PORT),
    "OPENAI_BASE_URL": "http://127.0.0.1:11434/v1",
    "OPENAI_API_KEY": "ollama",
}

# ---------------------------------------------------------------------------
# Module C - Tailscale / firewall / QR
# ---------------------------------------------------------------------------
TAILSCALE_WINGET_ID = "Tailscale.Tailscale"
TAILSCALE_CGNAT = "100.64.0.0/10"  # source range unique to Tailscale peers

FIREWALL_RULE_DSH = f"AI-Stack DeepSeek Harness {DSH_PORT} (Tailscale only)"
FIREWALL_RULE_HERMES = f"AI-Stack Hermes {HERMES_PORT} (Tailscale only)"

# ---------------------------------------------------------------------------
# Module D - autostart
# ---------------------------------------------------------------------------
STARTUP_BAT_NAME = "ai-stack-startup.bat"
STARTUP_VBS_NAME = "ai-stack-startup.vbs"
STARTUP_DIR = (
    Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
)

# ---------------------------------------------------------------------------
# Optional user overrides (applied at import time, see module docstring)
# ---------------------------------------------------------------------------
OVERRIDABLE_KEYS = {
    "NANBEIGE_GGUF_FILE",
    "NANBEIGE_HF_URL",
    "MODEL_KEEP_ALIVE",
    "DSH_PORT",
    "HERMES_REPO_URL",
    "HERMES_PIP_PACKAGE",
    "HERMES_PORT",
    "HERMES_START_CMD",
}


def load_overrides() -> dict:
    """Apply user overrides from ``config.json`` onto this module (idempotent)."""
    applied: dict = {}
    try:
        if not OVERRIDE_FILE.exists():
            return applied
        raw = json.loads(OVERRIDE_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return applied
        for key, value in raw.items():
            if key in OVERRIDABLE_KEYS and key in globals():
                globals()[key] = value
                applied[key] = value
    except (OSError, json.JSONDecodeError):
        # A broken override file must never take the whole app down.
        pass
    return applied


_overrides_applied = load_overrides()

# Derived values recomputed after overrides (ports / URLs may have changed).
DSH_BASE_URL = f"http://127.0.0.1:{DSH_PORT}"
if "NANBEIGE_HF_URL" not in _overrides_applied:
    NANBEIGE_HF_URL = (
        f"https://huggingface.co/{NANBEIGE_HF_REPO}/resolve/main/{NANBEIGE_GGUF_FILE}"
    )
FIREWALL_RULE_DSH = f"AI-Stack DeepSeek Harness {DSH_PORT} (Tailscale only)"
FIREWALL_RULE_HERMES = f"AI-Stack Hermes {HERMES_PORT} (Tailscale only)"
HERMES_ENV["PORT"] = str(HERMES_PORT)
