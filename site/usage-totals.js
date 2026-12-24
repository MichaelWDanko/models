import {usage} from "./usage.js";

export const total = key => usage.reduce((sum, row) => sum + (row[key] ?? 0), 0);
export const fresh = total("fresh"), cached = total("cached"), generated = total("generated");
// Count cached input on each request. Generated output already includes reasoning.
export const localTokens = fresh + cached + generated;
