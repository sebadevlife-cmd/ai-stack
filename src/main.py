"""AI-Stack entry point.

Modes
-----
(default)         Launch the dashboard GUI (auto-heals the stack on start).
--install         Headless full provisioning pipeline, then exit (used by CI
                  or power users). Add --no-ui to skip the dashboard.
--startup         Start the stack in the background and exit (used by the
                  hidden autostart script at login).
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# Allow `python src/main.py` from a source checkout.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402


def _setup_logging(verbose: bool = False) -> None:
    fmt = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
    level = logging.DEBUG if verbose else logging.INFO
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    try:
        from logging.handlers import RotatingFileHandler

        handlers.append(RotatingFileHandler(
            config.LOG_DIR / "ai-stack.log",
            maxBytes=1_000_000, backupCount=3, encoding="utf-8",
        ))
    except OSError:
        pass
    logging.basicConfig(level=level, format=fmt, handlers=handlers)


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog=config.APP_NAME,
        description="Orquestador del ecosistema de IA local (Ollama + DSH + Hermes + Tailscale)",
    )
    parser.add_argument("--install", action="store_true",
                        help="ejecutar el pipeline de instalación completo (headless)")
    parser.add_argument("--no-ui", action="store_true",
                        help="con --install: no abrir el dashboard al terminar")
    parser.add_argument("--startup", action="store_true",
                        help="levantar el stack en segundo plano y salir (login autostart)")
    parser.add_argument("--ensure-autostart", action="store_true",
                        help="solo escribir los scripts de autoarranque y salir")
    parser.add_argument("--version", action="version",
                        version=f"{config.APP_NAME} {config.APP_VERSION}")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    _setup_logging(args.verbose)
    log = logging.getLogger("aistack.main")

    if args.install:
        from orchestrator import full_provision

        def progress(text: str) -> None:
            log.info(text)

        results = full_provision(progress)
        failed = [key for key, res in results.items() if not getattr(res, "ok", False)]
        for key, res in results.items():
            log.info("%s", res)
        log.info("Instalación terminada: %d/%d pasos OK",
                 len(results) - len(failed), len(results))
        if args.no_ui:
            return 1 if failed else 0

    if args.ensure_autostart:
        from orchestrator import ensure_autostart

        log.info("%s", ensure_autostart())
        return 0

    if args.startup:
        from orchestrator import startup_sequence

        for key, res in startup_sequence(lambda text: log.info(text)).items():
            log.info("%s", res)
        return 0

    from ui import run

    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
