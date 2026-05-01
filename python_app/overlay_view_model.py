"""JSON view model for the standalone Tauri/React overlay (card reward only)."""

from __future__ import annotations

import json
import time
from typing import Any

from .overlay_settings import OverlaySettings
from .reward_advisor import CardRecommendation, RewardRecommendation, recommend
from .standalone_state import StandaloneState

VIEW_MODEL_VERSION = 2


def _settings_public(s: OverlaySettings) -> dict[str, Any]:
    return {
        "show_card_reward": s.show_card_reward,
        "alpha": round(max(0.35, min(1.0, s.alpha)), 4),
    }


def _serialize_card_rec(r: CardRecommendation, is_best: bool) -> dict[str, Any]:
    return {
        "name": r.name,
        "score": r.score,
        "tier": r.tier,
        "reason": (r.reason or "").strip(),
        "mobalytics_tier": r.mobalytics_tier,
        "wiki_tier": r.wiki_tier,
        "is_best": is_best,
    }


def reward_payload(
    state: StandaloneState,
    options: list[str],
    last_sig: str | None,
    cached: RewardRecommendation | None,
) -> tuple[dict[str, Any] | None, str | None, RewardRecommendation | None, bool, float]:
    """Compute (or reuse) a recommendation; return (payload, sig, cached_rec, did_compute, ms)."""
    if not options or not state.character:
        return None, None, None, False, 0.0

    sig = json.dumps(
        {
            "character": state.character,
            "deck": list(state.deck),
            "relics": list(state.relics),
            "options": list(options),
        },
        ensure_ascii=True,
        sort_keys=True,
    )

    rec: RewardRecommendation
    did_compute = False
    compute_ms = 0.0
    if sig == last_sig and cached is not None:
        rec = cached
    else:
        t0 = time.perf_counter()
        rec = recommend(
            character=state.character,
            deck=list(state.deck),
            relics=list(state.relics),
            options=list(options),
        )
        compute_ms = (time.perf_counter() - t0) * 1000.0
        did_compute = True

    rows = [_serialize_card_rec(r, r.name == rec.best_card) for r in rec.recommendations]
    out: dict[str, Any] = {
        "banner": "CHOOSE A CARD",
        "wiki_build_title": rec.wiki_build_title,
        "recommendations": rows,
        "warnings": list(rec.warnings),
        "archetype": rec.archetype,
    }
    return out, sig, rec, did_compute, compute_ms


def build_overlay_payload(
    settings: OverlaySettings,
    state: StandaloneState,
    options: list[str] | None,
    *,
    card_index: list[str] | None = None,
    relic_index: list[str] | None = None,
    reward_cache_sig: str | None = None,
    reward_cache_rec: RewardRecommendation | None = None,
) -> tuple[dict[str, Any], str | None, RewardRecommendation | None, int, float]:
    """Top-level payload sent to the React overlay via WebSocket."""
    advisor = None
    new_sig = reward_cache_sig
    new_rec = reward_cache_rec
    delta_count = 0
    delta_ms = 0.0

    if settings.show_card_reward and options:
        advisor, new_sig, new_rec, did_compute, ms = reward_payload(
            state, options, reward_cache_sig, reward_cache_rec
        )
        if did_compute:
            delta_count = 1
            delta_ms = ms

    payload: dict[str, Any] = {
        "version": VIEW_MODEL_VERSION,
        "state": state.to_dict(),
        "card_advisor": advisor,
        "settings": _settings_public(settings),
    }
    if card_index is not None:
        payload["card_index"] = card_index
    if relic_index is not None:
        payload["relic_index"] = relic_index
    return payload, new_sig, new_rec, delta_count, delta_ms
