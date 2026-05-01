"""Resolve the bundled ``data/`` directory both in source checkouts and frozen PyInstaller builds."""
from __future__ import annotations

import sys
from pathlib import Path


def data_dir() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "data"
    return Path(__file__).resolve().parent.parent / "data"


def appdata_dir() -> Path:
    """%APPDATA%\\BoberInSpire on Windows, ~/.config/boberinspire elsewhere."""
    import os

    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "BoberInSpire"
    return Path.home() / ".config" / "boberinspire"
