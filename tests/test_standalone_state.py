"""Tests for the in-memory user state used by the standalone advisor."""

from __future__ import annotations

import json

from python_app.standalone_state import StandaloneState


class TestStandaloneState:
    def test_set_full_round_trip(self):
        s = StandaloneState()
        s.set_full("Ironclad", ["Strike", "Strike", "Defend"], ["Burning Blood"])
        assert s.character == "Ironclad"
        assert s.deck == ["Strike", "Strike", "Defend"]
        assert s.relics == ["Burning Blood"]

    def test_add_remove_card(self):
        s = StandaloneState(character="Ironclad")
        s.add_card("Strike")
        s.add_card("Strike")
        s.add_card("Strike")
        s.add_card("Defend")
        assert s.deck == ["Strike", "Strike", "Strike", "Defend"]

        # remove by name removes only one occurrence
        s.remove_card(name="Strike")
        assert s.deck == ["Strike", "Strike", "Defend"]

        # remove by index
        s.remove_card(index=0)
        assert s.deck == ["Strike", "Defend"]

    def test_relics_dedup(self):
        s = StandaloneState(character="Ironclad")
        s.add_relic("Burning Blood")
        s.add_relic("Burning Blood")
        assert s.relics == ["Burning Blood"]
        s.add_relic("Akabeko")
        s.remove_relic(name="Burning Blood")
        assert s.relics == ["Akabeko"]

    def test_persistence_round_trip(self, tmp_path):
        path = tmp_path / "state.json"
        s = StandaloneState(character="Silent", deck=["Strike", "Defend"], relics=["Ring of the Snake"])
        s.save(path)
        assert path.exists()
        loaded = StandaloneState.load(path)
        assert loaded.character == "Silent"
        assert loaded.deck == ["Strike", "Defend"]
        assert loaded.relics == ["Ring of the Snake"]

    def test_load_missing_file_returns_empty(self, tmp_path):
        loaded = StandaloneState.load(tmp_path / "nope.json")
        assert loaded.character == ""
        assert loaded.deck == []
        assert loaded.relics == []

    def test_load_corrupt_file_returns_empty(self, tmp_path):
        path = tmp_path / "broken.json"
        path.write_text("not json", encoding="utf-8")
        loaded = StandaloneState.load(path)
        assert loaded.character == ""

    def test_to_dict_is_jsonable(self):
        s = StandaloneState(character="Defect", deck=["Zap"], relics=["Cracked Core"])
        d = s.to_dict()
        # Must round-trip cleanly through json
        json.loads(json.dumps(d))
        assert d == {"character": "Defect", "deck": ["Zap"], "relics": ["Cracked Core"]}
