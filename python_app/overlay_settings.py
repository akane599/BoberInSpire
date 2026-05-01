"""Persistent overlay UI prefs (transparency + card-reward toggle) in %APPDATA%\\BoberInSpire."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from ._paths import appdata_dir


@dataclass
class OverlaySettings:
    show_card_reward: bool = True
    alpha: float = 0.9  # 0.35 .. 1.0


def default_settings_path() -> Path:
    return appdata_dir() / "settings.json"


def load_settings(path: Path | None = None) -> OverlaySettings:
    p = path or default_settings_path()
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return OverlaySettings()
    try:
        return OverlaySettings(
            show_card_reward=bool(raw.get("show_card_reward", True)),
            alpha=float(raw.get("alpha", 0.9)),
        )
    except (TypeError, ValueError):
        return OverlaySettings()


def save_settings(settings: OverlaySettings, path: Path | None = None) -> None:
    p = path or default_settings_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        a = max(0.35, min(1.0, settings.alpha))
        data = asdict(settings)
        data["alpha"] = a
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass
