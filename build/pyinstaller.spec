# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the AI-Stack dashboard.

One-dir mode (not one-file): faster startup, no giant monolithic exe, and the
Inno Setup installer compresses the folder with lzma2 anyway.
"""
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).resolve().parent  # repo root (parent of build/)

icon = str(ROOT / "assets" / "icon.ico")
if not Path(icon).exists():
    icon = None

datas = [(str(ROOT / "assets"), "assets")]
datas += collect_data_files("customtkinter")   # themes/fonts shipped as data

a = Analysis(
    [str(ROOT / "src" / "main.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "qrcode",
        "qrcode.main",
        "qrcode.image.pil",
        "PIL._tkinter_finder",   # PIL <-> tkinter glue for frozen apps
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter.test", "test"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AI-Stack-Dashboard",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                 # AV-friendly: no UPX packing
    console=False,             # GUI app - no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    icon=icon,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AI-Stack-Dashboard",
)
