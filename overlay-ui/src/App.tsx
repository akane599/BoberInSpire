import { invoke } from "@tauri-apps/api/core";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import "./App.css";
import {
  CHARACTERS,
  type CardAdvisorSection,
  type Character,
  type OverlayPayload,
  type OverlaySettingsPayload,
  type StandaloneStatePayload,
} from "./overlayTypes";

const TIER_CLASS: Record<string, string> = {
  S: "tier-s",
  A: "tier-a",
  B: "tier-b",
  C: "tier-c",
  D: "tier-d",
};

const LOCALSTORAGE_KEY = "bober.standalone.v1";

type WSCmd =
  | { type: "set_settings"; show_card_reward?: boolean; alpha?: number }
  | { type: "state.set"; character: string; deck: string[]; relics: string[] }
  | { type: "state.add"; kind: "card" | "relic"; name: string }
  | { type: "state.remove"; kind: "card" | "relic"; name?: string; index?: number }
  | { type: "state.clear_deck" }
  | { type: "state.clear_relics" }
  | { type: "reward.score"; options: string[] }
  | { type: "reward.clear" }
  | { type: "close_overlay" };

function send(ws: WebSocket | null, cmd: WSCmd) {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  ws.send(JSON.stringify(cmd));
}

function CardAdvisorBlock({ data }: { data: CardAdvisorSection }) {
  return (
    <section className="panel card-advisor">
      <div className="reward-banner">{data.banner}</div>
      <div className="reward-sub">
        CARD REWARD {data.archetype && data.archetype !== "generic" ? `· ${data.archetype}` : ""}
      </div>
      {data.wiki_build_title && (
        <div className="wiki-hint">Deck fit (wiki builds): {data.wiki_build_title}</div>
      )}
      {data.recommendations.map((r, i) => (
        <div key={i} className="rec-block">
          <div
            className={`rec-line ${r.is_best ? "is-best" : ""} ${TIER_CLASS[r.tier] ?? "tier-low"}`}
          >
            {r.is_best ? "✔ BEST  " : `${r.tier}  `}
            {r.name} (score {r.score})
            {r.mobalytics_tier || r.wiki_tier
              ? `  [${[r.mobalytics_tier ? `M:${r.mobalytics_tier}` : "", r.wiki_tier ? `W:${r.wiki_tier}` : ""].filter(Boolean).join(" ")}]`
              : ""}
          </div>
          {r.reason ? <div className="rec-reason">• {r.reason}</div> : <div className="rec-spacer" />}
        </div>
      ))}
      {data.warnings.map((w, i) => (
        <div key={i} className="rec-warn">
          ⚠ {w}
        </div>
      ))}
    </section>
  );
}

function CharacterSelector({
  value,
  onChange,
  hasState,
}: {
  value: string;
  onChange: (next: Character) => void;
  hasState: boolean;
}) {
  const handle = (c: Character) => {
    if (c === value) return;
    if (hasState && !window.confirm(`Switch to ${c}? Your deck and relics will be cleared.`)) return;
    onChange(c);
  };
  return (
    <section className="panel character-selector">
      <div className="section-head">CHARACTER</div>
      <div className="char-grid">
        {CHARACTERS.map((c) => (
          <button
            key={c}
            type="button"
            className={`char-btn ${c === value ? "active" : ""}`}
            onClick={() => handle(c)}
          >
            {c}
          </button>
        ))}
      </div>
    </section>
  );
}

function Autocomplete({
  pool,
  placeholder,
  onPick,
  resetSignal,
}: {
  pool: string[];
  placeholder: string;
  onPick: (name: string) => void;
  resetSignal?: number;
}) {
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);

  useEffect(() => {
    setText("");
    setOpen(false);
  }, [resetSignal]);

  const matches = useMemo(() => {
    const q = text.replace(/[^a-z0-9]/gi, "").toLowerCase();
    if (!q) return [] as string[];
    const out: string[] = [];
    for (const name of pool) {
      const k = name.replace(/[^a-z0-9]/gi, "").toLowerCase();
      if (k.includes(q)) out.push(name);
      if (out.length >= 8) break;
    }
    return out;
  }, [pool, text]);

  const commit = (name: string) => {
    if (!name) return;
    onPick(name);
    setText("");
    setOpen(false);
    setActiveIdx(0);
  };

  return (
    <div className="autocomplete">
      <input
        type="text"
        value={text}
        placeholder={placeholder}
        onChange={(e) => {
          setText(e.target.value);
          setOpen(true);
          setActiveIdx(0);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => window.setTimeout(() => setOpen(false), 120)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setActiveIdx((i) => Math.min(matches.length - 1, i + 1));
          } else if (e.key === "ArrowUp") {
            e.preventDefault();
            setActiveIdx((i) => Math.max(0, i - 1));
          } else if (e.key === "Enter") {
            e.preventDefault();
            const pick = matches[activeIdx] ?? matches[0];
            if (pick) commit(pick);
          } else if (e.key === "Escape") {
            setOpen(false);
          }
        }}
      />
      {open && matches.length > 0 && (
        <ul className="autocomplete-menu">
          {matches.map((m, i) => (
            <li
              key={m}
              className={i === activeIdx ? "active" : ""}
              onMouseDown={(e) => {
                e.preventDefault();
                commit(m);
              }}
            >
              {m}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function DeckEditor({
  deck,
  pool,
  onAdd,
  onRemoveAt,
  onClear,
}: {
  deck: string[];
  pool: string[];
  onAdd: (name: string) => void;
  onRemoveAt: (idx: number) => void;
  onClear: () => void;
}) {
  const counts = useMemo(() => {
    const m = new Map<string, { count: number; firstIdx: number }>();
    deck.forEach((c, i) => {
      const e = m.get(c);
      if (e) e.count += 1;
      else m.set(c, { count: 1, firstIdx: i });
    });
    return Array.from(m.entries()).sort((a, b) => a[0].localeCompare(b[0]));
  }, [deck]);

  return (
    <section className="panel deck-editor">
      <div className="section-head deck-head">
        DECK ({deck.length})
        {deck.length > 0 && (
          <button type="button" className="btn-tiny ghost" onClick={onClear}>
            clear
          </button>
        )}
      </div>
      <Autocomplete pool={pool} placeholder="add card…" onPick={onAdd} />
      <div className="deck-pills">
        {counts.map(([name, info]) => (
          <span key={name} className="deck-pill">
            {info.count > 1 ? `${info.count}× ` : ""}
            {name}
            <button
              type="button"
              className="deck-pill-x"
              title="remove one"
              onClick={() => {
                const idx = deck.lastIndexOf(name);
                if (idx >= 0) onRemoveAt(idx);
              }}
            >
              ×
            </button>
          </span>
        ))}
      </div>
    </section>
  );
}

function RelicEditor({
  relics,
  pool,
  onAdd,
  onRemoveAt,
}: {
  relics: string[];
  pool: string[];
  onAdd: (name: string) => void;
  onRemoveAt: (idx: number) => void;
}) {
  return (
    <section className="panel relic-editor">
      <div className="section-head">RELICS ({relics.length})</div>
      <Autocomplete pool={pool} placeholder="add relic…" onPick={onAdd} />
      <div className="deck-pills">
        {relics.map((name, i) => (
          <span key={`${name}-${i}`} className="deck-pill">
            {name}
            <button
              type="button"
              className="deck-pill-x"
              title="remove"
              onClick={() => onRemoveAt(i)}
            >
              ×
            </button>
          </span>
        ))}
      </div>
    </section>
  );
}

function RewardInput({
  pool,
  onScore,
  onClear,
}: {
  pool: string[];
  onScore: (opts: string[]) => void;
  onClear: () => void;
}) {
  const [slots, setSlots] = useState<string[]>(["", "", ""]);
  const [upgrades, setUpgrades] = useState<boolean[]>([false, false, false]);
  const [resetTick, setResetTick] = useState(0);

  const setSlot = (i: number, v: string) => {
    setSlots((prev) => prev.map((p, idx) => (idx === i ? v : p)));
  };
  const toggleUpgrade = (i: number) => {
    setUpgrades((prev) => prev.map((u, idx) => (idx === i ? !u : u)));
  };

  const filled = slots.every((s) => s.trim().length > 0);

  const submit = () => {
    if (!filled) return;
    const opts = slots.map((s, i) => {
      const t = s.trim();
      if (!t) return t;
      if (upgrades[i] && !t.endsWith("+")) return `${t}+`;
      return t;
    });
    onScore(opts);
  };

  const reset = () => {
    setSlots(["", "", ""]);
    setUpgrades([false, false, false]);
    setResetTick((n) => n + 1);
    onClear();
  };

  return (
    <section className="panel reward-input">
      <div className="section-head">CARD REWARD INPUT</div>
      {[0, 1, 2].map((i) => (
        <div key={i} className="reward-slot">
          <span className="reward-slot-label">{i + 1}.</span>
          <Autocomplete
            pool={pool}
            placeholder="card name…"
            onPick={(name) => setSlot(i, name)}
            resetSignal={resetTick}
          />
          <span className="reward-slot-name">{slots[i] || "—"}</span>
          <label className="reward-upgrade">
            <input
              type="checkbox"
              checked={upgrades[i]}
              disabled={slots[i].trim().endsWith("+")}
              onChange={() => toggleUpgrade(i)}
            />
            +
          </label>
        </div>
      ))}
      <div className="reward-actions">
        <button type="button" className="btn primary" disabled={!filled} onClick={submit}>
          Rank
        </button>
        <button type="button" className="btn ghost" onClick={reset}>
          Clear
        </button>
      </div>
    </section>
  );
}

function SettingsModal({
  draft,
  onChange,
  onSave,
  onCancel,
}: {
  draft: OverlaySettingsPayload;
  onChange: (next: OverlaySettingsPayload) => void;
  onSave: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="modal-backdrop" role="presentation" onClick={onCancel}>
      <div className="modal" role="dialog" onClick={(e) => e.stopPropagation()}>
        <h2 className="modal-title">BoberInSpire — Settings</h2>
        <label className="set-row">
          <input
            type="checkbox"
            checked={Boolean(draft.show_card_reward)}
            onChange={(e) => onChange({ ...draft, show_card_reward: e.target.checked })}
          />
          <span>Show card advisor results</span>
        </label>
        <p className="modal-section">Transparency</p>
        <input
          type="range"
          min={0.35}
          max={1}
          step={0.05}
          value={draft.alpha}
          onChange={(e) => onChange({ ...draft, alpha: Number(e.target.value) })}
        />
        <div className="modal-actions">
          <button type="button" className="btn ghost" onClick={onCancel}>
            Cancel
          </button>
          <button type="button" className="btn primary" onClick={onSave}>
            Save &amp; apply
          </button>
        </div>
      </div>
    </div>
  );
}

function loadCachedState(): StandaloneStatePayload | null {
  try {
    const raw = window.localStorage.getItem(LOCALSTORAGE_KEY);
    if (!raw) return null;
    const v = JSON.parse(raw);
    if (typeof v?.character === "string" && Array.isArray(v?.deck) && Array.isArray(v?.relics)) {
      return { character: v.character, deck: v.deck.map(String), relics: v.relics.map(String) };
    }
  } catch {
    /* ignore */
  }
  return null;
}

function saveCachedState(s: StandaloneStatePayload): void {
  try {
    window.localStorage.setItem(LOCALSTORAGE_KEY, JSON.stringify(s));
  } catch {
    /* ignore */
  }
}

function defaultPayload(): OverlayPayload {
  const cached = loadCachedState();
  return {
    version: 2,
    state: cached ?? { character: "", deck: [], relics: [] },
    card_advisor: null,
    settings: { show_card_reward: true, alpha: 0.9 },
  };
}

function App() {
  const [payload, setPayload] = useState<OverlayPayload>(defaultPayload);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [draft, setDraft] = useState<OverlaySettingsPayload | null>(null);
  const [connected, setConnected] = useState(false);
  const [hydrated, setHydrated] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectRef = useRef(0);

  const connectWs = useCallback(() => {
    void (async () => {
      let url = "ws://127.0.0.1:18765";
      try {
        url = await invoke<string>("get_ws_url");
      } catch {
        /* plain web */
      }
      const ws = new WebSocket(url);
      wsRef.current = ws;
      ws.onopen = () => {
        reconnectRef.current = 0;
        setConnected(true);
        // Push cached state to backend so the next broadcast carries our deck/relics.
        const cached = loadCachedState();
        if (cached && (cached.character || cached.deck.length || cached.relics.length)) {
          send(ws, {
            type: "state.set",
            character: cached.character,
            deck: cached.deck,
            relics: cached.relics,
          });
        }
      };
      ws.onmessage = (ev) => {
        try {
          const p = JSON.parse(String(ev.data)) as OverlayPayload;
          if (p && typeof p.version === "number") {
            setPayload(p);
            saveCachedState(p.state);
            setHydrated(true);
          }
        } catch {
          /* ignore */
        }
      };
      ws.onclose = () => {
        wsRef.current = null;
        setConnected(false);
        const t = Math.min(10_000, 500 + reconnectRef.current * 500);
        reconnectRef.current += 1;
        window.setTimeout(() => connectWs(), t);
      };
    })();
  }, []);

  useEffect(() => {
    connectWs();
    return () => {
      wsRef.current?.close();
    };
  }, [connectWs]);

  const sendCmd = useCallback((cmd: WSCmd) => send(wsRef.current, cmd), []);

  const onCharacter = (c: Character) => {
    sendCmd({ type: "state.set", character: c, deck: [], relics: [] });
  };
  const onAddCard = (name: string) => sendCmd({ type: "state.add", kind: "card", name });
  const onRemoveCardAt = (index: number) =>
    sendCmd({ type: "state.remove", kind: "card", index });
  const onClearDeck = () => {
    if (window.confirm("Clear deck?")) sendCmd({ type: "state.clear_deck" });
  };
  const onAddRelic = (name: string) => sendCmd({ type: "state.add", kind: "relic", name });
  const onRemoveRelicAt = (index: number) =>
    sendCmd({ type: "state.remove", kind: "relic", index });
  const onScore = (options: string[]) => sendCmd({ type: "reward.score", options });
  const onClearReward = () => sendCmd({ type: "reward.clear" });

  const openSettings = () => {
    setDraft({ ...payload.settings });
    setSettingsOpen(true);
  };
  const saveSettings = () => {
    if (draft) {
      sendCmd({
        type: "set_settings",
        show_card_reward: draft.show_card_reward,
        alpha: draft.alpha,
      });
      setPayload((prev) => ({ ...prev, settings: { ...draft } }));
      setSettingsOpen(false);
      setDraft(null);
    }
  };
  const cancelSettings = () => {
    setSettingsOpen(false);
    setDraft(null);
  };

  const closeApp = async () => {
    sendCmd({ type: "close_overlay" });
    try {
      await getCurrentWindow().close();
    } catch {
      window.close();
    }
  };

  const cardPool = payload.card_index ?? [];
  const relicPool = payload.relic_index ?? [];
  const hasState =
    Boolean(payload.state.character) || payload.state.deck.length > 0 || payload.state.relics.length > 0;

  let status = "Connecting…";
  if (connected && hydrated) {
    status = payload.state.character
      ? `${payload.state.character} · deck ${payload.state.deck.length} · relics ${payload.state.relics.length}`
      : "Pick a character to begin";
  } else if (connected) {
    status = "Connected, waiting for backend…";
  }

  return (
    <div className="app-root" style={{ opacity: payload.settings.alpha }}>
      <header className="title-bar" data-tauri-drag-region>
        <span className="title-text" data-tauri-drag-region>
          ⚔ BOBER IN SPIRE
        </span>
        <div className="title-actions">
          <button type="button" className="icon-btn" title="Settings" onClick={openSettings}>
            ⚙
          </button>
          <button type="button" className="icon-btn close" title="Close" onClick={closeApp}>
            ✕
          </button>
        </div>
      </header>

      <div className="scroll-area">
        <CharacterSelector
          value={payload.state.character}
          onChange={onCharacter}
          hasState={hasState}
        />
        {payload.state.character && (
          <>
            <RewardInput pool={cardPool} onScore={onScore} onClear={onClearReward} />
            {payload.card_advisor && payload.settings.show_card_reward && (
              <CardAdvisorBlock data={payload.card_advisor} />
            )}
            <DeckEditor
              deck={payload.state.deck}
              pool={cardPool}
              onAdd={onAddCard}
              onRemoveAt={onRemoveCardAt}
              onClear={onClearDeck}
            />
            <RelicEditor
              relics={payload.state.relics}
              pool={relicPool}
              onAdd={onAddRelic}
              onRemoveAt={onRemoveRelicAt}
            />
          </>
        )}
      </div>

      <footer className="status-bar">{status}</footer>

      {settingsOpen && draft && (
        <SettingsModal
          draft={draft}
          onChange={setDraft}
          onSave={saveSettings}
          onCancel={cancelSettings}
        />
      )}
    </div>
  );
}

export default App;
