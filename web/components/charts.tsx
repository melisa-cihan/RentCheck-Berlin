"use client";
// Hand-built charts (no chart library): thin marks, 2px gaps, recessive grid, hover tooltips,
// legends with labels so identity never depends on colour alone.
import { type ReactNode, useRef, useState } from "react";
import { num, pct } from "@/lib/format";
import { CATEGORICAL, STATUS_COLOR, STATUS_ORDER } from "@/lib/palette";
import type { GroupStat, Status, Summary } from "@/lib/types";

interface Tip {
  x: number;
  y: number;
  content: ReactNode;
}

function useTip() {
  const ref = useRef<HTMLDivElement>(null);
  const [tip, setTip] = useState<Tip | null>(null);
  const show = (event: React.MouseEvent, content: ReactNode) => {
    const box = ref.current?.getBoundingClientRect();
    if (box) setTip({ x: event.clientX - box.left, y: event.clientY - box.top, content });
  };
  const node = tip && (
    <div
      className="pointer-events-none absolute z-10 max-w-xs -translate-x-1/2 -translate-y-full rounded-xl bg-ink px-3 py-2 text-[13px] text-bg"
      style={{ left: tip.x, top: tip.y - 10 }}
    >
      {tip.content}
    </div>
  );
  return { ref, show, hide: () => setTip(null), node };
}

export function Legend({ items }: { items: { label: string; color: string }[] }) {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1.5 text-sm text-muted">
      {items.map((i) => (
        <span key={i.label} className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded" style={{ background: i.color }} aria-hidden />
          {i.label}
        </span>
      ))}
    </div>
  );
}

/** One 100 % bar per category, segmented by status. */
export function StatusStack({ rows, statusLabel }: {
  rows: Summary["categories"]; statusLabel: Record<Status, string>;
}) {
  const t = useTip();
  return (
    <div ref={t.ref} className="relative" onMouseLeave={t.hide}>
      <div className="space-y-4">
        {rows.map((row) => {
          const total = STATUS_ORDER.reduce((s, c) => s + row.n[c], 0);
          return (
            <div key={row.key} className="grid grid-cols-[8.5rem_1fr_3rem] items-center gap-3 text-[15px] sm:grid-cols-[11rem_1fr_3.5rem]">
              <div className="truncate" title={row.label}>
                {row.label}
                <div className="tabular text-[13px] text-muted">{num(total)} Wohnungen</div>
              </div>
              <div className="flex h-6 gap-0.5 overflow-hidden rounded-md">
                {total === 0 && <div className="flex-1 rounded bg-subtle" />}
                {STATUS_ORDER.map((c) =>
                  row.n[c] > 0 ? (
                    <div
                      key={c}
                      className="h-full first:rounded-l last:rounded-r"
                      style={{ width: `${row.share[c] * 100}%`, background: STATUS_COLOR[c] }}
                      onMouseMove={(e) =>
                        t.show(e, (
                          <>
                            <strong>{row.label}</strong> · {statusLabel[c]}
                            <br />
                            {pct(row.share[c])} ({num(row.n[c])} Wohnungen)
                          </>
                        ))
                      }
                    />
                  ) : null,
                )}
              </div>
              <div className="tabular text-right text-lg font-semibold tracking-tight">{total ? pct(row.share.likely_over) : "–"}</div>
            </div>
          );
        })}
      </div>
      <div className="mt-4">
        <Legend items={STATUS_ORDER.map((c) => ({ label: statusLabel[c], color: STATUS_COLOR[c] }))} />
      </div>
      {t.node}
    </div>
  );
}

/** Horizontal bars: share of flats likely over the cap per group. */
export function ShareBars({ rows, color = CATEGORICAL[0] }: { rows: GroupStat[]; color?: string }) {
  const t = useTip();
  if (!rows.length) return <p className="text-sm text-muted">Noch zu wenige Wohnungen.</p>;
  return (
    <div ref={t.ref} className="relative space-y-2.5" onMouseLeave={t.hide}>
      {rows.map((r) => (
        <div
          key={r.key}
          className="grid grid-cols-[minmax(0,8rem)_1fr_3rem] sm:grid-cols-[minmax(0,13rem)_1fr_3.5rem] items-center gap-3 text-[15px]"
          onMouseMove={(e) =>
            t.show(e, (
              <>
                <strong>{r.label}</strong>
                <br />
                {pct(r.share)} wahrscheinlich über Grenze
                <br />
                Median {num(r.ratio, 2)}× Vergleichsmiete · {num(r.n)} Wohnungen
              </>
            ))
          }
        >
          <div className="truncate" title={r.label}>{r.label}</div>
          <div className="h-2.5 rounded-full bg-subtle">
            <div className="h-full rounded-full" style={{ width: `${(r.share ?? 0) * 100}%`, background: color }} />
          </div>
          <div className="tabular text-right font-semibold">{pct(r.share)}</div>
        </div>
      ))}
      {t.node}
    </div>
  );
}

/** Vertical bars over dates (new flats per day). */
export function DayColumns({ rows }: { rows: { date: string; n: number }[] }) {
  const t = useTip();
  const max = Math.max(1, ...rows.map((r) => r.n));
  return (
    <div ref={t.ref} className="relative" onMouseLeave={t.hide}>
      <div className="flex h-56 items-end gap-0.5 border-b border-border">
        {rows.map((r) => (
          <div
            key={r.date}
            className="flex h-full flex-1 items-end"
            onMouseMove={(e) =>
              t.show(e, (
                <>
                  {new Date(r.date).toLocaleDateString("de-DE")}: <strong>{num(r.n)}</strong> neue Wohnungen
                </>
              ))
            }
          >
            <div className="w-full rounded-t" style={{ height: `${(r.n / max) * 100}%`, background: CATEGORICAL[0] }} />
          </div>
        ))}
      </div>
      <div className="mt-2 flex justify-between text-[13px] text-muted">
        <span>{rows[0] && new Date(rows[0].date).toLocaleDateString("de-DE")}</span>
        <span>{rows.at(-1) && new Date(rows.at(-1)!.date).toLocaleDateString("de-DE")}</span>
      </div>
      {t.node}
    </div>
  );
}

/** Distributions as 2px step lines on a shared x-axis (overlaid bars would hide each other),
 * with labelled reference lines and a hover readout per bin. */
export function Histogram({ edges, series, marks }: {
  edges: number[];
  series: { label: string; counts: number[]; color: string }[];
  marks: { x: number; label: string }[];
}) {
  const t = useTip();
  const W = 1100, H = 300, pad = { l: 44, r: 12, t: 40, b: 28 };
  const x0 = edges[0], x1 = edges.at(-1)!;
  const sx = (x: number) => pad.l + ((x - x0) / (x1 - x0)) * (W - pad.l - pad.r);
  const shares = series.map((s) => {
    const total = s.counts.reduce((a, b) => a + b, 0) || 1;
    return s.counts.map((c) => c / total);
  });
  const max = Math.max(0.01, ...shares.flat());
  const sy = (v: number) => H - pad.b - (v / max) * (H - pad.t - pad.b);
  const step = (values: number[]) =>
    values.map((v, i) => `${i ? "L" : "M"}${sx(edges[i])},${sy(v)} L${sx(edges[i + 1])},${sy(v)}`).join(" ");
  const ticks = [0, 1, 2, 3, 4].filter((v) => v >= x0 && v <= x1);
  return (
    <div ref={t.ref} className="relative" onMouseLeave={t.hide}>
      <div className="overflow-x-auto"><svg viewBox={`0 0 ${W} ${H}`} className="w-full min-w-[44rem]" role="img" aria-label="Verteilung Miete zu Vergleichsmiete">
        {[0.5, 1].map((f) => (
          <g key={f}>
            <line x1={pad.l} x2={W - pad.r} y1={sy(max * f)} y2={sy(max * f)} stroke="rgb(var(--border))" />
            <text x={pad.l - 6} y={sy(max * f) + 4} fontSize={14} textAnchor="end" fill="rgb(var(--muted))">
              {pct(max * f)}
            </text>
          </g>
        ))}
        {marks.map((m, i) => (
          <g key={m.label}>
            <line x1={sx(m.x)} x2={sx(m.x)} y1={pad.t - 18 + i * 16} y2={H - pad.b} stroke="rgb(var(--muted))" strokeDasharray="4 3" />
            <text x={sx(m.x) + 5} y={pad.t - 22 + i * 16 + 12} fontSize={14} fill="rgb(var(--muted))">{m.label}</text>
          </g>
        ))}
        {series.map((s, si) => (
          <path key={s.label} d={step(shares[si])} fill="none" stroke={s.color} strokeWidth={2.5} strokeLinejoin="round" />
        ))}
        <line x1={pad.l} x2={W - pad.r} y1={H - pad.b} y2={H - pad.b} stroke="rgb(var(--border))" />
        {ticks.map((v) => (
          <text key={v} x={sx(v)} y={H - 8} fontSize={14} textAnchor={v === x1 ? "end" : "middle"} fill="rgb(var(--muted))">
            {v === 4 ? "≥ 4×" : `${v}×`}
          </text>
        ))}
        {edges.slice(0, -1).map((e, i) => (
          <rect
            key={e}
            x={sx(e)}
            y={pad.t}
            width={sx(edges[i + 1]) - sx(e)}
            height={H - pad.t - pad.b}
            fill="transparent"
            className="hover:fill-[rgb(var(--ink)/0.05)]"
            onMouseMove={(ev) =>
              t.show(ev, (
                <>
                  <strong>{num(e, 1)}–{num(edges[i + 1], 1)}× Vergleichsmiete</strong>
                  {series.map((s, si) => (
                    <div key={s.label} className="flex items-center gap-1.5">
                      <span className="h-0.5 w-3" style={{ background: s.color }} />
                      {s.label}: {pct(shares[si][i], 1)} ({num(s.counts[i])})
                    </div>
                  ))}
                </>
              ))
            }
          />
        ))}
      </svg></div>
      <Legend items={series.map((s) => ({ label: s.label, color: s.color }))} />
      {t.node}
    </div>
  );
}

/** Horizontal bars for one non-negative measure (e.g. mean |SHAP|). */
export function ValueBars({ rows, format, color = CATEGORICAL[0] }: {
  rows: { key: string; label: string; value: number }[];
  format: (v: number) => string;
  color?: string;
}) {
  const max = Math.max(...rows.map((r) => r.value), 1e-9);
  return (
    <div className="space-y-2.5">
      {rows.map((r) => (
        <div key={r.key} className="grid grid-cols-[minmax(0,8rem)_1fr_3.5rem] sm:grid-cols-[minmax(0,14rem)_1fr_4rem] items-center gap-3 text-[15px]">
          <div className="truncate" title={r.label}>{r.label}</div>
          <div className="h-2.5 rounded-full bg-subtle">
            <div className="h-full rounded-full" style={{ width: `${(r.value / max) * 100}%`, background: color }} />
          </div>
          <div className="tabular text-right font-semibold">{format(r.value)}</div>
        </div>
      ))}
    </div>
  );
}

/** Diverging bars around zero: effect of each group on the rent ratio (SHAP, ratio points). */
export function EffectBars({ groups, range }: {
  groups: { group: string; mean_shap: number; n: number }[];
  range: number;
}) {
  const t = useTip();
  const [up, down] = [CATEGORICAL[1], CATEGORICAL[0]];
  return (
    <div ref={t.ref} className="relative space-y-1" onMouseLeave={t.hide}>
      {groups.map((g) => {
        const width = `${(Math.abs(g.mean_shap) / range) * 50}%`;
        return (
          <div
            key={g.group}
            className="grid grid-cols-[minmax(0,10.5rem)_1fr] items-center gap-2 text-sm"
            onMouseMove={(e) =>
              t.show(e, (
                <>
                  <strong>{g.group}</strong>: {g.mean_shap >= 0 ? "+" : ""}
                  {num(g.mean_shap, 2)} Verhältnispunkte · {num(g.n)} Wohnungen
                </>
              ))
            }
          >
            <div className="truncate text-muted" title={g.group}>{g.group}</div>
            <div className="relative h-4">
              <div className="absolute inset-y-0 left-1/2 w-px bg-border" />
              <div
                className={g.mean_shap >= 0 ? "absolute inset-y-0 left-1/2 rounded-r" : "absolute inset-y-0 right-1/2 rounded-l"}
                style={{ width, background: g.mean_shap >= 0 ? up : down }}
              />
            </div>
          </div>
        );
      })}
      {t.node}
    </div>
  );
}
