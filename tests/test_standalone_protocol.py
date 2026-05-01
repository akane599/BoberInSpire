"""Tests for the WebSocket message protocol — drives OverlayHost._handle_client_message directly."""

from __future__ import annotations

import asyncio
import json

from python_app.overlay_host import OverlayHost
from python_app.overlay_view_model import build_overlay_payload


def _send(host: OverlayHost, payload: dict) -> None:
    asyncio.run(host._handle_client_message(json.dumps(payload)))


def _make_host(tmp_path, monkeypatch) -> OverlayHost:
    """OverlayHost that persists state under tmp_path instead of %APPDATA%."""
    monkeypatch.setattr(
        "python_app.standalone_state.default_state_path",
        lambda: tmp_path / "state.json",
    )
    monkeypatch.setattr(
        "python_app.overlay_settings.default_settings_path",
        lambda: tmp_path / "settings.json",
    )
    return OverlayHost(host="127.0.0.1", port=18799, debug=False)


class TestStateProtocol:
    def test_state_set_replaces_full(self, tmp_path, monkeypatch):
        host = _make_host(tmp_path, monkeypatch)
        _send(host, {
            "type": "state.set",
            "character": "Ironclad",
            "deck": ["Strike", "Defend"],
            "relics": ["Burning Blood"],
        })
        assert host._state.character == "Ironclad"
        assert host._state.deck == ["Strike", "Defend"]
        assert host._state.relics == ["Burning Blood"]
        # Persisted to disk
        assert (tmp_path / "state.json").exists()

    def test_state_set_rejects_unknown_character(self, tmp_path, monkeypatch):
        host = _make_host(tmp_path, monkeypatch)
        _send(host, {"type": "state.set", "character": "Wizard", "deck": [], "relics": []})
        assert host._state.character == ""

    def test_state_add_card_and_relic(self, tmp_path, monkeypatch):
        host = _make_host(tmp_path, monkeypatch)
        _send(host, {"type": "state.set", "character": "Ironclad", "deck": [], "relics": []})
        _send(host, {"type": "state.add", "kind": "card", "name": "Strike"})
        _send(host, {"type": "state.add", "kind": "card", "name": "Strike"})
        _send(host, {"type": "state.add", "kind": "relic", "name": "Burning Blood"})
        assert host._state.deck == ["Strike", "Strike"]
        assert host._state.relics == ["Burning Blood"]

    def test_state_remove_by_index(self, tmp_path, monkeypatch):
        host = _make_host(tmp_path, monkeypatch)
        _send(host, {
            "type": "state.set",
            "character": "Ironclad",
            "deck": ["Strike", "Defend", "Bash"],
            "relics": [],
        })
        _send(host, {"type": "state.remove", "kind": "card", "index": 1})
        assert host._state.deck == ["Strike", "Bash"]


class TestRewardScoring:
    def test_reward_score_picks_whirlwind_for_strength(self, tmp_path, monkeypatch):
        host = _make_host(tmp_path, monkeypatch)
        _send(host, {
            "type": "state.set",
            "character": "Ironclad",
            "deck": ["Strike", "Inflame", "Twin Strike", "Defend", "Defend", "Bash"],
            "relics": [],
        })
        _send(host, {"type": "reward.score", "options": ["Whirlwind", "Spite", "Perfected Strike"]})
        assert host._last_options == ["Whirlwind", "Spite", "Perfected Strike"]

        # The view-model layer is where recommend() is invoked; verify end-to-end:
        payload, _, _, _, _ = build_overlay_payload(
            host._settings, host._state, host._last_options
        )
        advisor = payload["card_advisor"]
        assert advisor is not None
        assert advisor["recommendations"][0]["name"] == "Whirlwind"
        assert advisor["archetype"] == "strength"

    def test_upgrade_suffix_grants_score_bonus(self, tmp_path, monkeypatch):
        host = _make_host(tmp_path, monkeypatch)
        _send(host, {
            "type": "state.set",
            "character": "Ironclad",
            "deck": ["Strike", "Strike", "Strike", "Defend"],
            "relics": [],
        })
        # Score baseline + upgraded
        _send(host, {"type": "reward.score", "options": ["Bash", "Iron Wave", "Pommel Strike"]})
        base, *_ = build_overlay_payload(host._settings, host._state, host._last_options)

        _send(host, {"type": "reward.score", "options": ["Bash+", "Iron Wave", "Pommel Strike"]})
        bumped, *_ = build_overlay_payload(host._settings, host._state, host._last_options)

        def score(p, name_prefix):
            for r in p["card_advisor"]["recommendations"]:
                if r["name"].rstrip("+") == name_prefix:
                    return r["score"]
            return -1

        assert score(bumped, "Bash") >= score(base, "Bash") + 5  # ≥ partial bonus (cap at 100)


class TestSettings:
    def test_set_settings_alpha_clamped(self, tmp_path, monkeypatch):
        host = _make_host(tmp_path, monkeypatch)
        _send(host, {"type": "set_settings", "alpha": 5.0})
        assert host._settings.alpha == 1.0
        _send(host, {"type": "set_settings", "alpha": 0.0})
        assert host._settings.alpha == 0.35

    def test_set_settings_show_card_reward_toggle(self, tmp_path, monkeypatch):
        host = _make_host(tmp_path, monkeypatch)
        _send(host, {"type": "set_settings", "show_card_reward": False})
        assert host._settings.show_card_reward is False
