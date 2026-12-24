import {usage} from "./usage.js";

export const total = key => usage.reduce((sum, row) => sum + (row[key] ?? 0), 0);
export const fresh = total("fresh"), cached = total("cached"), generated = total("generated");
// Count cached input on each request. Generated output already includes reasoning.
export const localTokens = fresh + cached + generated;

// Codex usage from planning through the final research response, before site work.
// The timed run is a subset of these conversations, not another contribution.
export const codex = {
  main: 79_031_393, subagents: 65_081_158,
  fresh: 4_246_464, cached: 139_472_887, generated: 393_200,
  run: 121_114_172, runCached: 117_071_739
};
export const codexTokens = codex.main + codex.subagents;
export const studyTokens = localTokens + codexTokens;
export const studyMillions = (studyTokens / 1_000_000).toFixed(1) + " million";
