"""Module E - the AI-Stack Dashboard (CustomTkinter control center).

Threading model
---------------
* Tkinter widgets are only ever touched from the main thread.
* Worker threads (status probes, installers, fixers) communicate through a
  single ``queue.Queue`` drained by ``after()`` callbacks:
      ("log", text)      -> append to the log box
      ("status", dict)   -> refresh the service indicators
      ("busy", bool)     -> enable/disable the action buttons
"""
from __future__ import annotations

import logging
import queue
import threading
import webbrowser

import customtkinter as ctk

import config
import installer
import network
import orchestrator
from core import status as status_mod

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

log = logging.getLogger("aistack.ui")

GREEN = "#22c55e"
RED = "#ef4444"
AMBER = "#f59e0b"
GRAY = "#6b7280"
ACCENT = "#6366f1"
CARD = ("#f8fafc", "#111827")

_SERVICE_KEYS = ("ollama", "dsh", "hermes", "tailscale")

_SERVICE_LABELS = {
    "ollama": "Ollama + nanbeige",
    "dsh": "DeepSeek Harness",
    "hermes": "Hermes",
    "tailscale": "Tailscale VPN",
}

# What the per-service "Fix" button runs (in a worker thread).
_FIXERS = {
    "ollama": lambda p: (installer.ensure_ollama(p), installer.ensure_nanbeige(p)),
    "dsh": lambda p: (orchestrator.start_dsh(p),),
    "hermes": lambda p: (installer.ensure_hermes(p), orchestrator.start_hermes(p)),
    "tailscale": lambda p: (network.ensure_tailscale(p), network.ensure_firewall_rules(p)),
}


class _QueueLogHandler(logging.Handler):
    """Bridges python logging records into the UI queue."""

    def __init__(self, ui_queue: "queue.Queue[tuple]") -> None:
        super().__init__()
        self.ui_queue = ui_queue
        self.setFormatter(logging.Formatter("%(message)s"))

    def emit(self, record: logging.LogRecord) -> None:  # pragma: no cover
        try:
            self.ui_queue.put(("log", self.format(record)))
        except Exception:  # noqa: BLE001
            pass


class Dashboard(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{config.APP_NAME} · Centro de Control")
        self.geometry("1020x780")
        self.minsize(940, 700)
        try:
            if config.ICON_FILE.exists():
                self.iconbitmap(str(config.ICON_FILE))
        except Exception:  # noqa: BLE001 - icon is cosmetic
            pass

        self._queue: "queue.Queue[tuple]" = queue.Queue()
        self._statuses: dict = {}
        self._busy_count = 0
        self._qr_images: dict = {}
        self._qr_labels: dict = {}
        self._qr_captions: dict = {}
        self._action_buttons: list[ctk.CTkButton] = []
        self._fix_buttons: dict[str, ctk.CTkButton] = {}

        self._build_layout()
        self._attach_logging()

        self.after(150, self._drain_queue)
        self.after(300, self._kickoff)

    # ------------------------------------------------------------------ layout
    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)
        self.grid_rowconfigure(3, weight=1)

        # --- header --------------------------------------------------------
        header = ctk.CTkFrame(self, corner_radius=14, fg_color=CARD)
        header.grid(row=0, column=0, padx=16, pady=(16, 8), sticky="ew")
        header.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            header, text="⚡ AI-Stack",
            font=ctk.CTkFont(size=26, weight="bold"),
        ).grid(row=0, column=0, padx=(18, 6), pady=12)
        ctk.CTkLabel(
            header,
            text=(f"v{config.APP_VERSION} · ecosistema de IA local · "
                  f"Ollama :{config.OLLAMA_PORT} · DSH :{config.DSH_PORT} · "
                  f"Hermes :{config.HERMES_PORT}"),
            font=ctk.CTkFont(size=13), text_color=GRAY,
        ).grid(row=0, column=1, padx=6, pady=12, sticky="w")

        # --- services --------------------------------------------------------
        services = ctk.CTkFrame(self, corner_radius=14, fg_color=CARD)
        services.grid(row=1, column=0, padx=16, pady=8, sticky="ew")
        for i, key in enumerate(_SERVICE_KEYS):
            dot = ctk.CTkLabel(services, text="●", text_color=GRAY,
                               font=ctk.CTkFont(size=20))
            dot.grid(row=i, column=0, padx=(18, 8), pady=8)
            ctk.CTkLabel(
                services, text=_SERVICE_LABELS[key],
                font=ctk.CTkFont(size=15, weight="bold"), width=170, anchor="w",
            ).grid(row=i, column=1, padx=6)
            detail = ctk.CTkLabel(services, text="comprobando…",
                                  font=ctk.CTkFont(size=13), text_color=GRAY,
                                  anchor="w", justify="left")
            detail.grid(row=i, column=2, padx=6, sticky="ew")
            services.grid_columnconfigure(2, weight=1)
            fix = ctk.CTkButton(
                services, text="Reparar", width=90, height=30,
                fg_color="transparent", border_width=1,
                border_color=ACCENT, text_color=ACCENT,
                command=lambda k=key: self._run_fixer(k),
            )
            fix.grid(row=i, column=3, padx=(6, 16), pady=6)
            self._fix_buttons[key] = fix
            self._statuses[key] = {"dot": dot, "detail": detail}

        # --- QR codes ----------------------------------------------------------
        qr_frame = ctk.CTkFrame(self, corner_radius=14, fg_color=CARD)
        qr_frame.grid(row=2, column=0, padx=16, pady=8, sticky="ew")
        qr_frame.grid_columnconfigure((0, 1), weight=1)
        for col, key in enumerate(("dsh", "hermes")):
            title = ctk.CTkLabel(
                qr_frame, text="DeepSeek Harness · móvil" if key == "dsh"
                else "Hermes · móvil",
                font=ctk.CTkFont(size=13, weight="bold"),
            )
            title.grid(row=0, column=col, pady=(10, 0))
            label = ctk.CTkLabel(qr_frame, text="")  # becomes the QR image
            label.grid(row=1, column=col, padx=12, pady=8)
            caption = ctk.CTkLabel(qr_frame, text="(esperando Tailscale…)",
                                   font=ctk.CTkFont(size=12), text_color=GRAY,
                                   wraplength=380)
            caption.grid(row=2, column=col, padx=10, pady=(0, 12))
            self._qr_labels[key] = label
            self._qr_captions[key] = caption

        # --- actions -----------------------------------------------------------
        actions = ctk.CTkFrame(self, corner_radius=14, fg_color=CARD)
        actions.grid(row=3, column=0, padx=16, pady=8, sticky="ew")
        for i in range(4):
            actions.grid_columnconfigure(i, weight=1)

        btn_specs = [
            ("Abrir UI de DeepSeek", self._open_dsh, ACCENT),
            ("Abrir UI de Hermes", self._open_hermes, "#10b981"),
            ("Instalar / Reparar todo", self._run_full_install, "#e11d48"),
            ("Activar autoarranque", self._enable_autostart, "transparent"),
        ]
        for col, (text, cmd, color) in enumerate(btn_specs):
            transparent = color == "transparent"
            btn = ctk.CTkButton(
                actions, text=text, height=40, corner_radius=10,
                fg_color=color,
                border_width=1 if transparent else 0,
                border_color=ACCENT if transparent else None,
                text_color=("#e0e7ff" if not transparent else ACCENT),
                font=ctk.CTkFont(size=14, weight="bold"),
                command=cmd,
            )
            btn.grid(row=0, column=col, padx=10, pady=14, sticky="ew")
            self._action_buttons.append(btn)

        # --- log ---------------------------------------------------------------
        logbox = ctk.CTkFrame(self, corner_radius=14, fg_color=CARD)
        logbox.grid(row=4, column=0, padx=16, pady=(8, 16), sticky="nsew")
        self.grid_rowconfigure(4, weight=2)
        logbox.grid_columnconfigure(0, weight=1)
        logbox.grid_rowconfigure(0, weight=1)
        self._log_box = ctk.CTkTextbox(logbox, font=ctk.CTkFont(family="Consolas", size=12),
                                       wrap="word")
        self._log_box.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        self._log_box.configure(state="disabled")

    def _attach_logging(self) -> None:
        handler = _QueueLogHandler(self._queue)
        handler.setLevel(logging.INFO)
        root = logging.getLogger()
        root.setLevel(logging.INFO)
        root.addHandler(handler)

    # ------------------------------------------------------------- queue / UI
    def _drain_queue(self) -> None:
        try:
            while True:
                kind, payload = self._queue.get_nowait()
                if kind == "log":
                    self._append_log(payload)
                elif kind == "status":
                    self._render_statuses(payload)
                elif kind == "qr":
                    self._render_qr(payload)
                elif kind == "busy":
                    self._set_busy(payload)
        except queue.Empty:
            pass
        self.after(150, self._drain_queue)

    def _append_log(self, text: str) -> None:
        self._log_box.configure(state="normal")
        self._log_box.insert("end", text + "\n")
        self._log_box.see("end")
        self._log_box.configure(state="disabled")

    def _render_statuses(self, snapshot: dict) -> None:
        for key, widgets in self._statuses.items():
            st = snapshot.get(key)
            if st is None:
                continue
            color = GREEN if st.ok else (AMBER if "not configured" in st.detail else RED)
            widgets["dot"].configure(text_color=color)
            widgets["detail"].configure(text=f"{st.label} — {st.detail}",
                                        text_color=("#d1d5db" if st.ok else color))

    def _render_qr(self, info: dict) -> None:
        urls = info.get("urls") or network.remote_urls()
        for key in ("dsh", "hermes"):
            self._qr_captions[key].configure(text=urls.get(key, "?"))
            path = (info.get("files") or {}).get(key)
            if path and path.exists():
                try:
                    from PIL import Image
                    img = ctk.CTkImage(light_image=Image.open(str(path)),
                                       dark_image=Image.open(str(path)),
                                       size=(168, 168))
                    self._qr_images[key] = img  # keep a reference alive
                    self._qr_labels[key].configure(image=img, text="")
                except Exception as exc:  # noqa: BLE001
                    log.warning("QR render failed: %r", exc)
                    self._qr_labels[key].configure(image=None, text="QR no disponible")

    def _set_busy(self, busy: bool) -> None:
        self._busy_count = max(0, self._busy_count + (1 if busy else -1))
        state = "normal" if self._busy_count == 0 else "disabled"
        for btn in self._action_buttons:
            btn.configure(state=state)
        for btn in self._fix_buttons.values():
            btn.configure(state=state)

    # --------------------------------------------------------------- workers
    def _worker(self, description: str, fn) -> None:
        """Run fn(progress) in a daemon thread, logging through the queue."""

        def progress(text: str) -> None:
            self._queue.put(("log", text))

        def runner() -> None:
            self._queue.put(("busy", True))
            self._queue.put(("log", f"── {description} ──"))
            try:
                results = fn(progress)
                for res in results or []:
                    self._queue.put(("log", str(res)))
            except Exception as exc:  # noqa: BLE001 - surfaced to the user
                self._queue.put(("log", f"[ERROR] {description}: {exc!r}"))
            finally:
                self._queue.put(("log", f"── {description}: terminado ──"))
                self._queue.put(("qr", network.generate_qr_codes()))
                self._queue.put(("status", status_mod.snapshot()))
                self._queue.put(("busy", False))

        threading.Thread(target=runner, daemon=True, name=description).start()

    def _run_full_install(self) -> None:
        self._worker("Instalación / reparación completa",
                     lambda p: list(orchestrator.full_provision(p).values()))

    def _run_fixer(self, key: str) -> None:
        fixer = _FIXERS[key]
        self._worker(f"Reparando {key}", lambda p: list(fixer(p)))

    def _enable_autostart(self) -> None:
        self._worker("Autoarranque", lambda p: [orchestrator.ensure_autostart(p)])

    def _open_dsh(self) -> None:
        webbrowser.open(network.remote_urls()["dsh"])

    def _open_hermes(self) -> None:
        webbrowser.open(network.remote_urls()["hermes"])

    # -------------------------------------------------------------- startup
    def _kickoff(self) -> None:
        self._append_log(f"Bienvenido a {config.APP_NAME} v{config.APP_VERSION}")
        if orchestrator.is_first_run():
            self._append_log("Primera ejecución detectada: lanzando instalación completa…")
            self.after(600, self._run_full_install)
        else:
            self._append_log("Verificando y levantando servicios en segundo plano…")
            self._worker("Arranque del stack",
                         lambda p: list(orchestrator.startup_sequence(p).values()))
        self._poll_status_forever()

    def _poll_status_forever(self) -> None:
        def probe() -> None:
            try:
                snap = status_mod.snapshot()
            except Exception as exc:  # noqa: BLE001
                log.warning("status probe failed: %r", exc)
                return
            self._queue.put(("status", snap))

        threading.Thread(target=probe, daemon=True, name="status-probe").start()
        self.after(5000, self._poll_status_forever)


def run() -> None:
    Dashboard().mainloop()
