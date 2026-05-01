"""Standalone advisor launcher: starts the WebSocket bridge and (optionally) spawns the Tauri overlay."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import threading
import time

from .overlay_host import (
    DEFAULT_WS_HOST,
    DEFAULT_WS_PORT,
    OverlayHost,
    resolve_overlay_exe,
)


def run(host: str, port: int, debug: bool, no_overlay_exe: bool) -> None:
    ws_url = f"ws://{host}:{port}"
    overlay = OverlayHost(host=host, port=port, debug=debug)
    overlay.start()

    overlay_proc: subprocess.Popen | None = None

    def shutdown_and_exit() -> None:
        if overlay_proc and overlay_proc.poll() is None:
            try:
                overlay_proc.terminate()
            except OSError:
                pass
        time.sleep(0.1)
        os._exit(0)

    overlay.set_on_shutdown(shutdown_and_exit)

    if not no_overlay_exe:
        exe = resolve_overlay_exe()
        forced = os.environ.get("BOBER_OVERLAY_EXE", "").strip()
        if forced and not exe:
            print(
                f"[BoberInSpire] BOBER_OVERLAY_EXE is set but file not found: {forced!r}",
                file=sys.stderr,
            )
            sys.exit(1)
        if exe:
            env = {**os.environ, "BOBER_OVERLAY_WS_URL": ws_url}
            try:
                overlay_proc = subprocess.Popen(
                    [str(exe)],
                    env=env,
                    cwd=str(exe.parent),
                )
                print(f"[BoberInSpire] Overlay UI: {exe}")
            except OSError as exc:
                print(f"[BoberInSpire] Failed to start overlay UI: {exc}", file=sys.stderr)
                sys.exit(1)
        else:
            print(
                "[BoberInSpire] No Tauri overlay binary found.\n"
                "  Build with: cd overlay-ui && npm install && npm run tauri build\n"
                f"  Or set BOBER_OVERLAY_EXE. WebSocket bridge: {ws_url}"
            )

    if overlay_proc is not None:
        def watch_child() -> None:
            code = overlay_proc.wait()
            print(f"[BoberInSpire] Overlay UI exited ({code}). Shutting down.")
            os._exit(0)

        threading.Thread(target=watch_child, name="OverlayChildWatch", daemon=True).start()

    print(f"[BoberInSpire] Standalone advisor ready on {ws_url}.")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        shutdown_and_exit()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="BoberInSpire",
        description="Slay the Spire 2 Card Reward Advisor (standalone)",
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("BOBER_OVERLAY_WS_HOST", DEFAULT_WS_HOST),
        help="WebSocket bind host (default 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("BOBER_OVERLAY_WS_PORT", str(DEFAULT_WS_PORT))),
        help="WebSocket bind port (default 18765)",
    )
    parser.add_argument(
        "--no-overlay-exe",
        action="store_true",
        help="Do not spawn the Tauri overlay (useful for `npm run tauri dev`)",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Print perf logs to stdout",
    )
    args = parser.parse_args()

    run(
        host=args.host,
        port=args.port,
        debug=args.debug,
        no_overlay_exe=args.no_overlay_exe,
    )


if __name__ == "__main__":
    main()
