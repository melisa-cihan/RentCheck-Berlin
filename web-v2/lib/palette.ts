// One place for every colour. Status and categorical colours are CSS variables (app/globals.css)
// with separate, validated steps for light and dark mode; status always comes with a label.
import type { Status } from "./types";

export const STATUS_COLOR: Record<Status, string> = {
  likely_over: "rgb(var(--over))",
  uncertain: "rgb(var(--unclear))",
  likely_compliant: "rgb(var(--ok))",
};
export const STATUS_ORDER: Status[] = ["likely_over", "uncertain", "likely_compliant"];
export const CATEGORICAL = ["rgb(var(--cat-1))", "rgb(var(--cat-2))", "rgb(var(--cat-3))"];

/** Transparent tint of any CSS colour, e.g. for badge backgrounds. */
export const tint = (color: string, percent: number) =>
  `color-mix(in srgb, ${color} ${percent}%, transparent)`;

// Map ramp: one red, light to dark (hex, because MapLibre cannot read CSS variables). On the dark
// background the order turns around, so high values stay the most visible.
const LIGHT = ["#f7e6e3", "#efc7c1", "#e4a199", "#d5746b", "#c0473f", "#982b25", "#661813"];
const DARK = ["#33211f", "#54292a", "#7d3531", "#a8473f", "#cf6a60", "#e8988f", "#fad7d2"];
export const ramp = (dark: boolean) => (dark ? DARK : LIGHT);
export const NO_DATA = "#b9bbc4";

/** Ramp colour for ``value`` scaled to [lo, hi]. */
export function rampColor(value: number, lo: number, hi: number, dark: boolean): string {
  const colors = ramp(dark);
  const t = Math.min(Math.max((value - lo) / (hi - lo), 0), 1);
  return colors[Math.round(t * (colors.length - 1))];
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
