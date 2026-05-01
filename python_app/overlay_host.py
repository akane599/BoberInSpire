"""WebSocket host for the standalone Tauri/React overlay.

Inbound message types (JSON):
  - set_settings: alpha or show_card_reward toggle.
  - state.set:    {character, deck:[...], relics:[...]} replace full state.
  - state.add:    {kind:"card"|"relic", name:"..."}.
  - state.remove: {kind:"card"|"relic", name:"...", index:?int}.
  - state.clear_deck / state.clear_relics.
  - reward.score: {options:[c1, c2, c3]} -> compute & broadcast advisor block.
  - reward.clear: drop the current advisor block.
  - close_overlay: trigger shutdown callback.

Each broadcast pushes a single OverlayPayload (see overlay_view_model.build_overlay_payload).
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

from websockets.asyncio.server import ServerConnection, serve

from .card_db import card_names_for_character, relic_names_for_character
from .overlay_settings import OverlaySettings, load_settings, save_settings
from .overlay_view_model import build_overlay_payload
from .reward_advisor import RewardRecommendation
from .standalone_state import StandaloneState, VALID_CHARACTERS

DEFAULT_WS_HOST = "127.0.0.1"
DEFAULT_WS_PORT = 18765
PERF_LOG_INTERVAL_S = 5.0
DEBOUNCE_S = 0.05


class OverlayHost:
    """Asyncio WebSocket server on a background thread; pushes overlay payloads on state changes."""

    def __init__(
        self,
        *,
        host: str = DEFAULT_WS_HOST,
        port: int = DEFAULT_WS_PORT,
        debug: bool = False,
    ):
        self.host = host
        self.port = port
        self.debug = debug
        self._settings = load_settings()
        self._state = StandaloneState.load()
        self._last_options: list[str] = []
        self._reward_cache_sig: str | None = None
        self._reward_cache_rec: RewardRecommendation | None = None

        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._clients: set[ServerConnection] = set()
        self._debounce_handle: asyncio.TimerHandle | None = None
        self._last_payload_sig: str | None = None

        self._perf_render_count = 0
        self._perf_render_ms_total = 0.0
        self._perf_reward_rec_count = 0
        self._perf_reward_rec_ms_total = 0.0
        self._perf_last_log_ts = time.time()

        self._on_shutdown: Callable[[], None] | None = None

    def set_on_shutdown(self, cb: Callable[[], None] | None) -> None:
        self._on_shutdown = cb

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run_loop, name="OverlayWS", daemon=True)
        self._thread.start()
        deadline = time.time() + 5.0
        while self._loop is None and time.time() < deadline:
            time.sleep(0.02)
        if self._loop is None:
            raise RuntimeError("Overlay WebSocket loop failed to start")

    def notify_update(self) -> None:
        loop = self._loop
        if not loop or loop.is_closed():
            return
        try:
            loop.call_soon_threadsafe(self._schedule_broadcast)
        except RuntimeError:
            pass

    def _schedule_broadcast(self) -> None:
        if not self._loop or self._loop.is_closed():
            return
        if self._debounce_handle:
            self._debounce_handle.cancel()
            self._debounce_handle = None
        self._debounce_handle = self._loop.call_later(DEBOUNCE_S, self._do_broadcast)

    def _do_broadcast(self) -> None:
        self._debounce_handle = None
        asyncio.create_task(self._broadcast_payload())

    def _run_loop(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)

        async def runner():
            async def handler(websocket: ServerConnection):
                self._clients.add(websocket)
                self._schedule_broadcast()
                try:
                    async for message in websocket:
                        await self._handle_client_message(message)
                finally:
                    self._clients.discard(websocket)

            try:
                server = await serve(handler, self.host, self.port)
            except OSError as exc:
                print(
                    f"[BoberInSpire] WebSocket bind failed on {self.host}:{self.port}: {exc}\n"
                    "  Another overlay may be running, or the port is taken.\n"
                    "  Set BOBER_OVERLAY_WS_PORT to a free port (e.g. 18766) and retry.",
                    file=sys.stderr,
                )
                await asyncio.Future()

            await server.serve_forever()

        try:
            self._loop.run_until_complete(runner())
        finally:
            self._loop.close()

    async def _handle_client_message(self, raw: str) -> None:
        try:
            msg: dict[str, Any] = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return
        mtype = msg.get("type")

        if mtype == "set_settings":
            s = self._settings
            if "show_card_reward" in msg:
                s.show_card_reward = bool(msg["show_card_reward"])
            if "alpha" in msg:
                try:
                    s.alpha = max(0.35, min(1.0, float(msg["alpha"])))
                except (TypeError, ValueError):
                    pass
            save_settings(s)
            self._last_payload_sig = None
            self.notify_update()

        elif mtype == "state.set":
            character = str(msg.get("character", "")).strip()
            if character and character not in VALID_CHARACTERS:
                character = ""
            self._state.set_full(
                character=character,
                deck=list(msg.get("deck") or []),
                relics=list(msg.get("relics") or []),
            )
            self._state.save()
            self._reward_cache_sig = None
            self._reward_cache_rec = None
            self._last_options = []
            self.notify_update()

        elif mtype == "state.add":
            kind = msg.get("kind")
            name = str(msg.get("name", "")).strip()
            if not name:
                return
            if kind == "card":
                self._state.add_card(name)
            elif kind == "relic":
                self._state.add_relic(name)
            else:
                return
            self._state.save()
            self._reward_cache_sig = None
            self.notify_update()

        elif mtype == "state.remove":
            kind = msg.get("kind")
            name = msg.get("name")
            idx = msg.get("index")
            try:
                idx_int = int(idx) if idx is not None else None
            except (TypeError, ValueError):
                idx_int = None
            if kind == "card":
                self._state.remove_card(name=str(name) if name else None, index=idx_int)
            elif kind == "relic":
                self._state.remove_relic(name=str(name) if name else None, index=idx_int)
            else:
                return
            self._state.save()
            self._reward_cache_sig = None
            self.notify_update()

        elif mtype == "state.clear_deck":
            self._state.clear_deck()
            self._state.save()
            self._reward_cache_sig = None
            self.notify_update()

        elif mtype == "state.clear_relics":
            self._state.clear_relics()
            self._state.save()
            self._reward_cache_sig = None
            self.notify_update()

        elif mtype == "reward.score":
            opts_raw = msg.get("options") or []
            opts = [str(o).strip() for o in opts_raw if str(o).strip()]
            self._last_options = opts
            self.notify_update()

        elif mtype == "reward.clear":
            self._last_options = []
            self._reward_cache_sig = None
            self.notify_update()

        elif mtype == "close_overlay":
            if self._on_shutdown:
                self._on_shutdown()

    async def _broadcast_payload(self) -> None:
        if not self._clients:
            return
        t0 = time.perf_counter()

        card_index = card_names_for_character(self._state.character) if self._state.character else None
        relic_index = relic_names_for_character(self._state.character) if self._state.character else None

        payload, new_sig, new_rec, rdc, rdm = build_overlay_payload(
            self._settings,
            self._state,
            self._last_options,
            card_index=card_index,
            relic_index=relic_index,
            reward_cache_sig=self._reward_cache_sig,
            reward_cache_rec=self._reward_cache_rec,
        )
        self._reward_cache_sig = new_sig
        self._reward_cache_rec = new_rec
        if rdc:
            self._perf_reward_rec_count += rdc
            self._perf_reward_rec_ms_total += rdm

        sig = json.dumps(payload, sort_keys=True, ensure_ascii=True)
        if sig == self._last_payload_sig:
            return
        self._last_payload_sig = sig

        dt_ms = (time.perf_counter() - t0) * 1000.0
        self._perf_render_count += 1
        self._perf_render_ms_total += dt_ms
        self._maybe_log_perf()

        text = json.dumps(payload, ensure_ascii=True)
        dead: list[ServerConnection] = []
        for ws in self._clients:
            try:
                await ws.send(text)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._clients.discard(ws)

    def _maybe_log_perf(self) -> None:
        if not self.debug:
            return
        now = time.time()
        if now - self._perf_last_log_ts < PERF_LOG_INTERVAL_S:
            return
        self._perf_last_log_ts = now

        def _avg(total: float, count: int) -> float:
            return (total / count) if count > 0 else 0.0

        print(
            "[BoberInSpire][Perf] "
            f"renders={self._perf_render_count} avg_render_ms={_avg(self._perf_render_ms_total, self._perf_render_count):.2f} "
            f"reward_recs={self._perf_reward_rec_count} avg_reward_rec_ms={_avg(self._perf_reward_rec_ms_total, self._perf_reward_rec_count):.2f}"
        )


def resolve_overlay_exe() -> Path | None:
    env = os.environ.get("BOBER_OVERLAY_EXE")
    if env:
        p = Path(env)
        if p.is_file():
            return p
    root = Path(__file__).resolve().parent.parent
    bundled = root / "BoberInSpireOverlay.exe"
    if bundled.is_file():
        return bundled
    for rel in (
        "overlay-ui/src-tauri/target/release/bober-inspire-overlay.exe",
        "overlay-ui/src-tauri/target/debug/bober-inspire-overlay.exe",
    ):
        cand = root / rel
        if cand.is_file():
            return cand
    return None
