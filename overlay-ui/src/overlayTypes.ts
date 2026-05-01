/** Mirrors python_app/overlay_view_model.py payload (v2) — standalone advisor only. */

export type Character = "Ironclad" | "Silent" | "Defect" | "Regent" | "Necrobinder";

export const CHARACTERS: Character[] = ["Ironclad", "Silent", "Defect", "Regent", "Necrobinder"];

export type OverlaySettingsPayload = {
  show_card_reward: boolean;
  alpha: number;
};

export type StandaloneStatePayload = {
  character: string;
  deck: string[];
  relics: string[];
};

export type CardRecRow = {
  name: string;
  score: number;
  tier: string;
  reason: string;
  mobalytics_tier: string | null;
  wiki_tier: string | null;
  is_best: boolean;
};

export type CardAdvisorSection = {
  banner: string;
  wiki_build_title: string | null;
  recommendations: CardRecRow[];
  warnings: string[];
  archetype: string;
};

export type OverlayPayload = {
  version: number;
  state: StandaloneStatePayload;
  card_advisor: CardAdvisorSection | null;
  settings: OverlaySettingsPayload;
  card_index?: string[];
  relic_index?: string[];
};
