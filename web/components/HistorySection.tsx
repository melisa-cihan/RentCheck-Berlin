"use client";
// Asking rents then and now: yearly medians (2011–2016 from the Wayback Machine, today from the
// own collection) and the change per district.
import { useRef, useState, type ReactNode } from "react";
import { Legend } from "@/components/charts";
import { Card, SectionTitle } from "@/components/ui";
import { num, pct } from "@/lib/format";
import { CATEGORICAL } from "@/lib/palette";
import type { RentHistory } from "@/lib/types";

const [THEN, NOW] = [CATEGORICAL[0], CATEGORICAL[1]];

export function HistorySection({ history }: { history: RentHistory }) {
  const first = history.yearly[0];
  const base = history.yearly.find((y) => y.year === history.base_year)!;
  const last = history.yearly.at(-1)!;
  return (
    <section>
      <SectionTitle id="damals" title={`Angebotsmieten sind seit ${base.year} um ${pct(last.median / base.median - 1)} gestiegen`}>
        Median der Angebots-Kaltmiete auf ImmoScout24: {num(first.median, 2)} €/m² ({first.year}),{" "}
        {num(base.median, 2)} €/m² ({base.year}), heute {num(last.median, 2)} €/m². Historische Werte aus
        archivierten Suchseiten (Wayback Machine), jede Anzeige einmal pro Jahr.
      </SectionTitle>
      <div className="mt-4 grid gap-4 lg:grid-cols-5">
        <Card className="lg:col-span-2" title="Median €/m² pro Jahr" note="Balken: mittlere 50 % der Angebote (25.–75. Perzentil).">
          <YearChart rows={history.yearly} />
        </Card>
        <Card
          className="lg:col-span-3"
          title={`Bezirke: ${history.base_year} → ${history.current_year}`}
          note="Median der Angebotsmiete je Bezirk; Bezirke mit mindestens 30 Angeboten in beiden Jahren."
        >
          <Dumbbells rows={history.bezirke} base={history.base_year} current={history.current_year} />
        </Card>
      </div>
    </section>
  );
}

function useTooltip() {
  const ref = useRef<HTMLDivElement>(null);
  const [tip, setTip] = useState<{ x: number; y: number; content: ReactNode } | null>(null);
  const show = (e: React.MouseEvent, content: ReactNode) => {
    const box = ref.current?.getBoundingClientRect();
    if (box) setTip({ x: e.clientX - box.left, y: e.clientY - box.top, content });
  };
  const node = tip && (
    <div
      className="pointer-events-none absolute z-10 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-xl bg-ink px-3 py-2 text-[13px] text-bg"
      style={{ left: tip.x, top: tip.y - 10 }}
    >
      {tip.content}
    </div>
  );
  return { ref, show, hide: () => setTip(null), node };
}

function YearChart({ rows }: { rows: RentHistory["yearly"] }) {
  const t = useTooltip();
  const W = 460, H = 380, pad = { l: 34, r: 12, t: 16, b: 28 };
  // Even spacing per year, plus one extra slot that marks the gap before today.
  const slots = rows.length + 1;
  const x = (i: number) => pad.l + ((i + (i === rows.length - 1 ? 1 : 0) + 0.5) / slots) * (W - pad.l - pad.r);
  const max = Math.ceil(Math.max(...rows.map((r) => r.p75)) / 5) * 5;
  const y = (v: number) => H - pad.b - (v / max) * (H - pad.t - pad.b);
  const historic = rows.slice(0, -1);
  const gapX = (x(rows.length - 2) + x(rows.length - 1)) / 2;
  return (
    <div ref={t.ref} className="relative" onMouseLeave={t.hide}>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Median der Angebotsmiete pro Jahr">
        {[0, max / 2, max].map((v) => (
          <g key={v}>
            <line x1={pad.l} x2={W - pad.r} y1={y(v)} y2={y(v)} stroke="rgb(var(--border))" />
            <text x={pad.l - 6} y={y(v) + 4} fontSize={13} textAnchor="end" fill="rgb(var(--muted))">{v}</text>
          </g>
        ))}
        <text x={gapX} y={y(max) + 12} fontSize={12} textAnchor="middle" fill="rgb(var(--muted))">keine Daten</text>
        <line x1={gapX} x2={gapX} y1={y(max) + 18} y2={H - pad.b} stroke="rgb(var(--border))" strokeDasharray="3 3" />
        <polyline
          points={historic.map((r, i) => `${x(i)},${y(r.median)}`).join(" ")}
          fill="none"
          stroke={THEN}
          strokeWidth={2.5}
        />
        <line
          x1={x(historic.length - 1)}
          y1={y(historic.at(-1)!.median)}
          x2={x(rows.length - 1)}
          y2={y(rows.at(-1)!.median)}
          stroke="rgb(var(--muted))"
          strokeWidth={1.5}
          strokeDasharray="4 4"
        />
        {rows.map((r, i) => {
          const color = i === rows.length - 1 ? NOW : THEN;
          return (
            <g
              key={r.year}
              onMouseMove={(e) =>
                t.show(e, (
                  <>
                    <strong>{r.year}</strong>: Median {num(r.median, 2)} €/m²
                    <br />
                    mittlere 50 %: {num(r.p25, 2)}–{num(r.p75, 2)} € · {num(r.n)} Angebote
                  </>
                ))
              }
            >
              <rect x={x(i) - 10} y={pad.t} width={20} height={H - pad.t - pad.b} fill="transparent" />
              <rect x={x(i) - 3} y={y(r.p75)} width={6} height={y(r.p25) - y(r.p75)} rx={3} fill={color} fillOpacity={0.25} />
              <circle cx={x(i)} cy={y(r.median)} r={4.5} fill={color} stroke="rgb(var(--surface))" strokeWidth={2} />
              <text x={x(i)} y={H - 9} fontSize={13} textAnchor="middle" fill="rgb(var(--muted))">{r.year}</text>
            </g>
          );
        })}
        {[0, rows.length - 1].map((i) => (
          <text key={i} x={x(i)} y={y(rows[i].p75) - 6} fontSize={13} fontWeight={600} textAnchor="middle" fill="rgb(var(--ink))">
            {num(rows[i].median, 2)}
          </text>
        ))}
      </svg>
      {t.node}
    </div>
  );
}

function Dumbbells({ rows, base, current }: { rows: RentHistory["bezirke"]; base: string; current: string }) {
  const t = useTooltip();
  const max = Math.ceil(Math.max(...rows.map((r) => r.now)) / 5) * 5;
  const pos = (v: number) => `${(v / max) * 100}%`;
  return (
    <div ref={t.ref} className="relative" onMouseLeave={t.hide}>
      <div className="space-y-2">
        {rows.map((r) => (
          <div
            key={r.bezirk}
            className="grid grid-cols-[minmax(0,8rem)_1fr_3.5rem] sm:grid-cols-[minmax(0,13rem)_1fr_4rem] items-center gap-3 text-[15px]"
            onMouseMove={(e) =>
              t.show(e, (
                <>
                  <strong>{r.bezirk}</strong>: {num(r.then, 2)} € ({base}, {num(r.n_then)} Angebote) → {num(r.now, 2)} € (
                  {current}, {num(r.n_now)})
                </>
              ))
            }
          >
            <div className="truncate" title={r.bezirk}>{r.bezirk}</div>
            <div className="relative h-5">
              <div className="absolute top-1/2 h-1 -translate-y-1/2 rounded-full bg-border" style={{ left: pos(r.then), width: `calc(${pos(r.now)} - ${pos(r.then)})` }} />
              <div className="absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-surface" style={{ left: pos(r.then), background: THEN }} />
              <div className="absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-surface" style={{ left: pos(r.now), background: NOW }} />
            </div>
            <div className="tabular text-right font-semibold">+{num(r.change * 100)} %</div>
          </div>
        ))}
      </div>
      <div className="mt-2 flex justify-between pl-[8.75rem] pr-[4.25rem] sm:pl-[13.75rem] sm:pr-[4.75rem] text-[13px] text-muted">
        <span>0 €/m²</span>
        <span>{max} €/m²</span>
      </div>
      <div className="mt-3">
        <Legend items={[{ label: base, color: THEN }, { label: `${current} (heute)`, color: NOW }]} />
      </div>
      {t.node}
    </div>
  );
}
