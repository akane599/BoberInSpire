from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ._paths import data_dir
from .utils import fuzzy_codex_lookup, normalize_codex_key, strip_bbcode

_DB: dict[str, dict[str, Any]] = {}
_RELIC_DB: list[dict[str, Any]] = []


def _card_file() -> Path:
    return data_dir() / "spire_codex_cards.json"


def _relic_file() -> Path:
    return data_dir() / "spire_codex_relics.json"


CHARACTER_COLORS: dict[str, set[str]] = {
    "Ironclad": {"ironclad", "colorless", "curse", "status"},
    "Silent": {"silent", "colorless", "curse", "status"},
    "Defect": {"defect", "colorless", "curse", "status"},
    "Regent": {"regent", "colorless", "curse", "status"},
    "Necrobinder": {"necrobinder", "colorless", "curse", "status"},
}


def load_card_db(path: Path | None = None) -> dict[str, dict[str, Any]]:
    global _DB
    if _DB:
        return _DB

    path = path or _card_file()
    if not path.exists():
        return _DB

    with open(path, encoding="utf-8") as f:
        raw = json.load(f)

    for entry in raw:
        name_lower = normalize_codex_key(entry["name"])
        _DB[name_lower] = {
            "id": entry.get("id", ""),
            "name": entry["name"],
            "description": strip_bbcode(entry.get("description", "")),
            "type": entry.get("type", ""),
            "cost": entry.get("cost", ""),
            "rarity": entry.get("rarity", ""),
            "color": entry.get("color", ""),
        }

    return _DB


def lookup_card(name: str) -> dict[str, Any] | None:
    return fuzzy_codex_lookup(load_card_db(), name)


def enrich_card_description(name: str) -> str:
    info = lookup_card(name)
    if info:
        return info["description"]
    return ""


def card_names_for_character(character: str) -> list[str]:
    """Sorted card names matching the character's color allowlist (plus colorless/curse/status)."""
    db = load_card_db()
    colors = CHARACTER_COLORS.get((character or "").strip(), None)
    out: list[str] = []
    for entry in db.values():
        if colors is None or entry.get("color", "").lower() in colors:
            out.append(entry["name"])
    return sorted(set(out))


def load_relic_db(path: Path | None = None) -> list[dict[str, Any]]:
    global _RELIC_DB
    if _RELIC_DB:
        return _RELIC_DB
    path = path or _relic_file()
    if not path.exists():
        return _RELIC_DB
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    for entry in raw:
        _RELIC_DB.append(
            {
                "name": entry.get("name", ""),
                "pool": entry.get("pool", ""),
                "rarity": entry.get("rarity", ""),
            }
        )
    return _RELIC_DB


def relic_names_for_character(character: str) -> list[str]:
    """Sorted relic names whose pool is shared or matches the selected character."""
    relics = load_relic_db()
    char = (character or "").strip().lower()
    out: list[str] = []
    for entry in relics:
        pool = entry.get("pool", "").lower()
        if pool == "shared" or pool == char or not char:
            name = entry.get("name", "")
            if name:
                out.append(name)
    return sorted(set(out))
