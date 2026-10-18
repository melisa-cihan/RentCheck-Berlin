// Colours from the validated reference palette (dataviz guidelines): status colours always come
// with a label, one blue ramp for magnitudes, categorical slots 1-3.
import type { Status } from "./types";

export const STATUS_COLOR: Record<Status, string> = {
  likely_over: "#d03b3b",
  uncertain: "#fab219",
  likely_compliant: "#0ca30c",
};
export const STATUS_ORDER: Status[] = ["likely_over", "uncertain", "likely_compliant"];
export const CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a"];
export const BLUE_RAMP = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"];
export const NO_DATA = "#c8c8c8";

/** Ramp colour for ``value`` scaled to [lo, hi]. */
export function rampColor(value: number, lo: number, hi: number): string {
  const t = Math.min(Math.max((value - lo) / (hi - lo), 0), 1);
  return BLUE_RAMP[Math.round(t * (BLUE_RAMP.length - 1))];
}

/** Map measures. */
export type Measure = "share" | "ratio";

/** Ramp domain: observed range rounded outwards to 0.1, so differences between areas stay visible. */
export function domain(values: number[]): [number, number] {
  if (!values.length) return [0, 1];
  const lo = Math.floor(Math.min(...values) * 10) / 10;
  const hi = Math.ceil(Math.max(...values) * 10) / 10;
  return hi > lo ? [lo, hi] : [lo, lo + 0.1];
}
