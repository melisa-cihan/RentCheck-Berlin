"use client";
// 100 windows of a Berlin facade as a plain elevation drawing: one window per 100 assessed flats.
// Filled red = likely over the limit, half filled = unclear, empty = likely compliant.
import { motion } from "motion/react";
import { STATUS_COLOR, STATUS_ORDER } from "@/lib/palette";
import type { Status } from "@/lib/types";

const COLS = 20;
const ROWS = 5;
const CELL = { w: 56, h: 74 };
const PANE = { w: 30, h: 48 };
const WIDTH = COLS * CELL.w;
const HEIGHT = ROWS * CELL.h + 24;

/** Shares as whole windows that add up to 100 (largest remainder). */
export function toHundred(share: Record<Status, number>): Record<Status, number> {
  const parts = STATUS_ORDER.map((s) => ({ s, floor: Math.floor(share[s] * 100), rest: (share[s] * 100) % 1 }));
  let left = 100 - parts.reduce((sum, p) => sum + p.floor, 0);
  for (const p of [...parts].sort((a, b) => b.rest - a.rest)) {
    if (left-- <= 0) break;
    p.floor += 1;
  }
  return Object.fromEntries(parts.map((p) => [p.s, p.floor])) as Record<Status, number>;
}

export function Pane({ status }: { status: Status }) {
  return (
    <>
      <rect width={PANE.w} height={PANE.h} fill="rgb(var(--bg))" />
      {status === "likely_over" && <rect width={PANE.w} height={PANE.h} fill={STATUS_COLOR.likely_over} />}
      {status === "uncertain" && <rect y={PANE.h / 2} width={PANE.w} height={PANE.h / 2} fill={STATUS_COLOR.uncertain} />}
      <rect width={PANE.w} height={PANE.h} fill="none" stroke={status === "likely_over" ? STATUS_COLOR.likely_over : "rgb(var(--ink))"} strokeWidth={1.5} />
      <path
        d={`M${PANE.w / 2} 0V${PANE.h}M0 ${PANE.h / 3}H${PANE.w}`}
        stroke={status === "likely_over" ? "rgb(var(--bg))" : "rgb(var(--ink))"}
        strokeWidth={1.5}
      />
    </>
  );
}

export function Facade({ counts, label }: { counts: Record<Status, number>; label: string }) {
  // Column by column, so the share can be read along the facade.
  const flats = STATUS_ORDER.flatMap((s) => Array<Status>(counts[s]).fill(s));
  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="block w-full" role="img" aria-label={label}>
      <path d={`M0 1H${WIDTH}M0 9H${WIDTH}M0 ${HEIGHT - 1}H${WIDTH}`} stroke="rgb(var(--ink))" strokeWidth={1.5} />
      {Array.from({ length: ROWS - 1 }, (_, r) => (
        <path key={r} d={`M0 ${24 + (r + 1) * CELL.h - 10}H${WIDTH}`} stroke="rgb(var(--border))" strokeWidth={1.5} />
      ))}
      {flats.map((status, i) => {
        const [col, row] = [Math.floor(i / ROWS), i % ROWS];
        return (
          <g key={i} transform={`translate(${col * CELL.w + (CELL.w - PANE.w) / 2} ${24 + row * CELL.h})`}>
            <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: col * 0.03, duration: 0.3 }}>
              <Pane status={status} />
            </motion.g>
          </g>
        );
      })}
    </svg>
  );
}
