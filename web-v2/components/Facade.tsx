"use client";
// 100 arched windows at night: one window per 100 assessed flats.
// Lit red = likely over the limit, half lit = unclear, dark = likely compliant.
import { motion } from "motion/react";
import { STATUS_ORDER } from "@/lib/palette";
import type { Status } from "@/lib/types";

const COLS = 20;
const ROWS = 5;
const CELL = { w: 56, h: 76 };
const PANE = { w: 34, h: 56 };
const ARCH = `M0 ${PANE.h - 6}V${PANE.w / 2}A${PANE.w / 2} ${PANE.w / 2} 0 0 1 ${PANE.w} ${PANE.w / 2}V${PANE.h - 6}a6 6 0 0 1-6 6H6a6 6 0 0 1-6-6Z`;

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

/** Gradients used by every pane; render once per page. */
export function PaneDefs() {
  return (
    <svg width="0" height="0" className="absolute" aria-hidden>
      <defs>
        <radialGradient id="lit" cx="0.35" cy="0.25" r="0.95">
          <stop offset="0.15" stopColor="#ffb59d" />
          <stop offset="0.5" stopColor="#ec5b4b" />
          <stop offset="1" stopColor="#7c1a1c" />
        </radialGradient>
        <linearGradient id="half" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0.45" stopColor="rgb(var(--pane, var(--hue)))" stopOpacity="0.12" />
          <stop offset="0.55" stopColor="rgb(var(--pane, var(--hue)))" stopOpacity="0.85" />
        </linearGradient>
      </defs>
    </svg>
  );
}

export function Pane({ status }: { status: Status }) {
  if (status === "likely_over") return <path d={ARCH} fill="url(#lit)" />;
  return (
    <path
      d={ARCH}
      fill={status === "uncertain" ? "url(#half)" : "rgb(var(--pane, var(--hue)) / 0.06)"}
      stroke="rgb(var(--pane, var(--hue)))"
      strokeOpacity={status === "uncertain" ? 0.7 : 0.45}
      strokeWidth={1.25}
    />
  );
}

export function Facade({ counts, label }: { counts: Record<Status, number>; label: string }) {
  // Column by column, so the share can be read along the facade.
  const flats = STATUS_ORDER.flatMap((s) => Array<Status>(counts[s]).fill(s));
  return (
    <svg viewBox={`0 0 ${COLS * CELL.w} ${ROWS * CELL.h - 18}`} className="block w-full" role="img" aria-label={label}>
      {flats.map((status, i) => {
        const [col, row] = [Math.floor(i / ROWS), i % ROWS];
        return (
          <g key={i} transform={`translate(${col * CELL.w + (CELL.w - PANE.w) / 2} ${1 + row * CELL.h})`}>
            <motion.g
              initial={{ opacity: 0 }}
              whileInView={{ opacity: 1 }}
              viewport={{ once: true }}
              transition={{ delay: col * 0.03, duration: 0.35 }}
            >
              <Pane status={status} />
            </motion.g>
          </g>
        );
      })}
    </svg>
  );
}
