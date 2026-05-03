## BoberInSpire – Slay the Spire 2 Card Reward Advisor

![Combat Assistant overlay](data/media/overlay_UI.png)

BoberInSpire is a **standalone**, semi-transparent always-on-top overlay that helps you pick the right card on Slay the Spire 2's **Choose a Card** screen. It runs entirely outside the game — no DLL, no game folder modifications, **safe for multiplayer**.

### What it does

- **Card reward advisor** — type the three offered cards on the reward screen; the overlay ranks them with **BEST**, a tier letter (S/A/B/C/D), a blended numeric score, and a short reason. Combines **[Mobalytics](https://mobalytics.gg/slay-the-spire-2/tier-lists/cards) S/A/B/C/D** tiers with **[slaythespire-2.com](https://slaythespire-2.com/) wiki** tiers, then layers your deck's archetype (strength, exhaust, shiv, claw, etc.) and matching wiki build guides on top.
- **Upgraded cards** — flag a reward card with the `+` checkbox (or type `Bash+`) to apply a small upgrade-score bonus.
- **Per-character builds** — pick Ironclad / Silent / Defect / Regent / Necrobinder; deck and relic autocomplete is filtered to that class.
- **Persistent deck** — your deck and relics are remembered between sessions (saved to `%APPDATA%\BoberInSpire\standalone_state.json` and the browser's localStorage).

#### Card pick advisor (screenshot)

![Card reward advisor with Mobalytics tiers](data/media/cardpick_UI.png)

### Why standalone?

The previous releases shipped a Harmony-based C# mod that exported live combat state from the game process. That works great solo but caused issues in multiplayer. The current build extracts the advisor into a self-contained app that you simply run alongside the game — you type/select cards manually as rewards appear, and the overlay does the heavy lifting.

---

## How it works

```
┌────────────────────────────────────────────┐
│  BoberInSpireOverlay.exe (Tauri shell)     │
│  React UI: character / deck / relics       │
│            + 3-slot reward input           │
└──────────────┬─────────────────────────────┘
               │ ws://127.0.0.1:18765
               ▼
┌────────────────────────────────────────────┐
│  bober-advisor-sidecar.exe (PyInstaller)   │
│  WebSocket host                            │
│  reward_advisor.recommend()                │
│  Mobalytics + wiki tier lookups            │
│  Build guide / archetype matching          │
└────────────────────────────────────────────┘
```

The Tauri overlay window and the Python advisor both run on your machine; they talk over a local WebSocket. The game is not touched.

---

## Install (players)

1. Download **`BoberInSpire_Setup_<version>.exe`** from the project Releases page.
2. Run the installer. The default location is `Program Files\BoberInSpire`.
3. Launch **BoberInSpire Advisor** from the Start Menu (or desktop shortcut).
4. Pick a character and start adding cards to your deck. When the **Choose a Card** screen appears in-game, type the three card names into the reward slots and press **Rank**.

Tip: if you already had the old mod-based BoberInSpire installed, delete `BoberInSpire.dll`, `BoberInSpire.pck`, and `BoberInSpire.json` from your `Slay the Spire 2\mods\` folder. The new version does not need them.

### Refreshing tier and build data

From the repo root:

```bat
python scripts\update_build_and_tier_data.py
```

Refreshes:
- `data/tier_lists/slaythespire2_com_cards.json` from [slaythespire-2.com](https://slaythespire-2.com/)
- `data/build_guides/*/wiki_builds.json` from [slaythespire-2.com/builds](https://slaythespire-2.com/builds)
- `data/build_guides/ironclad/mobalytics_builds.json` from the Mobalytics Ironclad guide
- `data/build_guides/*/guide_archetypes.json` generated from local `guide.md` files

`python_app/reward_advisor.py` consumes these files at runtime, so refreshing data updates scoring without code changes.

---

## Run from source (development)

Prerequisites: **Python 3.11+**, **[Node.js](https://nodejs.org/)** (LTS), and **[Rust](https://rustup.rs/)** (`cargo` in PATH).

```bat
py -3.11 -m pip install -r requirements.txt
```

**Two-terminal dev loop:**

Terminal 1 (Python advisor):
```bat
py -3.11 -m python_app.main --no-overlay-exe
```

Terminal 2 (Tauri dev server):
```bat
cd overlay-ui
npm install
npm run tauri dev
```

The dev overlay reads `BOBER_OVERLAY_WS_URL` if set, otherwise connects to `ws://127.0.0.1:18765`.

**Single-window release run** — build the Tauri release once, then start Python alone:

```bat
cd overlay-ui
npm install
npm run tauri build
copy src-tauri\target\release\bober-inspire-overlay.exe ..\BoberInSpireOverlay.exe
cd ..
py -3.11 -m python_app.main
```

The Python launcher auto-spawns `BoberInSpireOverlay.exe` if it sits next to the `python_app` folder, or you can point `BOBER_OVERLAY_EXE` at the binary.

---

## Build the installer (maintainer)

```bat
build_standalone.bat
iscc installer.iss
```

`build_standalone.bat` produces `dist\BoberInSpire\` containing:

- `bober-advisor-sidecar.exe` — PyInstaller bundle of `python_app/` plus `data/`
- `BoberInSpireOverlay.exe` — Tauri overlay shell
- `run_overlay.bat` — convenience launcher (just runs the sidecar)

`iscc installer.iss` then produces `dist\BoberInSpire_Setup_<version>.exe`.

Bump the version in `installer.iss` (`#define MyAppVersion`) before each release.

---

## Tests

```bat
py -3.11 -m pytest tests/
```

Covers:
- `reward_advisor.recommend()` archetype detection and scoring
- `StandaloneState` persistence and mutation
- WebSocket protocol round-trips (`state.set`, `state.add`, `reward.score`, settings)
- Utility helpers (BBCode stripping, fuzzy lookup)

---

## Data sources & acknowledgments

- **Card / relic data:** [Spire Codex](https://spire-codex.com/) ([repo](https://github.com/ptrlrd/spire-codex)) — many thanks for making this dataset available.
- **Card tiers:** [Mobalytics – Slay the Spire 2 card tier list](https://mobalytics.gg/slay-the-spire-2/tier-lists/cards) and [slaythespire-2.com](https://slaythespire-2.com/).
- **Build guides:** scraped from [slaythespire-2.com/builds](https://slaythespire-2.com/builds) and the Mobalytics Ironclad guide.

---

## Overlay controls

- **Drag window** — click and drag the custom title bar.
- **Resize** — drag the bottom-right grip.
- **Close** — click the **✕** in the title bar.
- **Settings (⚙)** — toggle the card-advisor panel and adjust transparency. Saved across sessions.

---

## Troubleshooting

### "No Tauri overlay binary found"

The launcher could not locate `BoberInSpireOverlay.exe`. Either run the installer (which bundles it) or build it yourself: `cd overlay-ui && npm install && npm run tauri build`, then copy `overlay-ui\src-tauri\target\release\bober-inspire-overlay.exe` next to `python_app\` as `BoberInSpireOverlay.exe`.

### Tauri build fails with `tauri.conf.json has unknown property $schema / productName / app / bundle / devUrl / frontendDist`

This means a **Tauri v1 CLI** is being invoked against a Tauri v2 config. The repo pins `@tauri-apps/cli` to `^2` (currently 2.10.x), but a stale local `node_modules` or a global v1 install can hijack the build.

Fix:

```bat
cd overlay-ui
rmdir /s /q node_modules
del package-lock.json
npm install
npx tauri --version    REM must print 2.x.x
npm run tauri build
```

If `npx tauri --version` still prints `1.x`, a global `tauri` is on PATH — find it with `where tauri` and remove (or `npm uninstall -g @tauri-apps/cli`), then repeat. As a belt-and-braces alternative, `build_standalone.bat` calls Tauri v2 explicitly via `npx -p @tauri-apps/cli@^2 tauri build`.

### Tauri build fails with `error: linker 'link.exe' not found` or `cargo: command not found`

You need **Rust** on PATH. Install from <https://rustup.rs>, then close and reopen your terminal so PATH refreshes.
