"""User-entered character / deck / relics for the standalone advisor — persisted to %APPDATA%."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from ._paths import appdata_dir

VALID_CHARACTERS = ("Ironclad", "Silent", "Defect", "Regent", "Necrobinder")
DECK_HARD_CAP = 200
RELIC_HARD_CAP = 60


def default_state_path() -> Path:
    return appdata_dir() / "standalone_state.json"


@dataclass
class StandaloneState:
    character: str = ""
    deck: list[str] = field(default_factory=list)
    relics: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path | None = None) -> "StandaloneState":
        p = path or default_state_path()
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            return cls()
        return cls(
            character=str(raw.get("character", "")).strip(),
            deck=[str(c) for c in raw.get("deck", []) if isinstance(c, str)],
            relics=[str(r) for r in raw.get("relics", []) if isinstance(r, str)],
        )

    def save(self, path: Path | None = None) -> None:
        p = path or default_state_path()
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        except OSError:
            pass

    def to_dict(self) -> dict:
        return {
            "character": self.character,
            "deck": list(self.deck),
            "relics": list(self.relics),
        }

    def set_full(self, character: str, deck: list[str], relics: list[str]) -> None:
        self.character = (character or "").strip()
        self.deck = [str(c) for c in (deck or []) if c][:DECK_HARD_CAP]
        self.relics = [str(r) for r in (relics or []) if r][:RELIC_HARD_CAP]

    def add_card(self, name: str) -> None:
        if not name or len(self.deck) >= DECK_HARD_CAP:
            return
        self.deck.append(name)

    def remove_card(self, name: str | None = None, index: int | None = None) -> None:
        if index is not None and 0 <= index < len(self.deck):
            del self.deck[index]
            return
        if name:
            for i, c in enumerate(self.deck):
                if c == name:
                    del self.deck[i]
                    return

    def add_relic(self, name: str) -> None:
        if not name or len(self.relics) >= RELIC_HARD_CAP:
            return
        if name in self.relics:
            return
        self.relics.append(name)

    def remove_relic(self, name: str | None = None, index: int | None = None) -> None:
        if index is not None and 0 <= index < len(self.relics):
            del self.relics[index]
            return
        if name and name in self.relics:
            self.relics.remove(name)

    def clear_deck(self) -> None:
        self.deck = []

    def clear_relics(self) -> None:
        self.relics = []
