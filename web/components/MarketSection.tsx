"use client";
// Time on market (Kaplan-Meier per class) and the change of the Mietspiegel 2024 -> 2026.
import { Legend, ValueBars } from "@/components/charts";
import { Card } from "@/components/ui";
import { num, pct } from "@/lib/format";
import { CATEGORICAL, STATUS_COLOR } from "@/lib/palette";
import type { MietspiegelChange, Status, TimeOnMarket } from "@/lib/types";

const WOHNLAGE_LABEL: Record<string, string> = { einfach: "einfache Lage", mittel: "mittlere Lage", gut: "gute Lage" };

export function TimeOnMarketCard({ data }: { data: TimeOnMarket }) {
  const groups = data.by_class;
  const days = Math.max(1, ...groups.flatMap((g) => g.curve.map((p) => p.day)));
  const W = 460, H = 220, pad = { l: 44, r: 10, t: 10, b: 26 };
  const x = (d: number) => pad.l + (d / days) * (W - pad.l - pad.r);
  const y = (s: number) => pad.t + (1 - s) * (H - pad.t - pad.b);
  const ready = groups.some((g) => g.median_days !== null);
  return (
    <Card
      title="Wie lange bleiben Angebote online?"
      note={`Kaplan-Meier: Anteil regulärer Wohnungen, die nach x Tagen noch online sind. Offline = ${data.offline_after_hours} h nicht mehr gesehen; Bestand vom ersten Tag ausgeschlossen.`}
    >
      {!ready && (
        <p className="mb-4 rounded-2xl bg-unclear/20 p-4 text-sm">
          Erst {num(data.offline)} von {num(data.n)} Wohnungen sind offline – aussagekräftig ab etwa Mitte November
          (mindestens {data.min_events} Abgänge je Gruppe).
        </p>
      )}
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Verweildauer der Angebote">
        {[0, 0.5, 1].map((s) => (
          <g key={s}>
            <line x1={pad.l} x2={W - pad.r} y1={y(s)} y2={y(s)} stroke="rgb(var(--border))" />
            <text x={pad.l - 6} y={y(s) + 4} fontSize={13} textAnchor="end" fill="rgb(var(--muted))">{pct(s)}</text>
          </g>
        ))}
        {groups.map((g) => (
          <path
            key={g.key}
            d={g.curve.map((p, i) => `${i ? "H" + x(p.day) + "V" : "M" + x(p.day) + ","}${y(p.survival)}`).join("")}
            fill="none"
            stroke={STATUS_COLOR[g.key as Status]}
            strokeWidth={2.5}
          />
        ))}
        <text x={x(0)} y={H - 8} fontSize={13} fill="rgb(var(--muted))">0</text>
        <text x={x(days)} y={H - 8} fontSize={13} textAnchor="end" fill="rgb(var(--muted))">{days} Tage</text>
      </svg>
      <div className="mt-2">
        <Legend
          items={groups.map((g) => ({
            label: `${g.label}: ${g.median_days !== null ? `Median ${num(g.median_days, 1)} Tage` : `${g.offline} von ${g.n} offline`}`,
            color: STATUS_COLOR[g.key as Status],
          }))}
        />
      </div>
    </Card>
  );
}

export function MietspiegelChangeCard({ data }: { data: MietspiegelChange }) {
  const [old, now] = data.editions;
  const rows = Object.keys(WOHNLAGE_LABEL)
    .filter((key) => data.by_wohnlage[key]?.median_change != null)
    .map((key) => ({ key, label: WOHNLAGE_LABEL[key], value: data.by_wohnlage[key].median_change! }));
  return (
    <Card
      title={`Mietspiegel ${old} → ${now}`}
      note="Änderung des Mittelwerts im Mietspiegelfeld derselben Wohnung (Median über die bewerteten regulären Wohnungen, Baujahr bis 2022)."
    >
      <div className="tabular text-6xl font-semibold tracking-tight">
        {data.overall.median_change !== null ? `${data.overall.median_change >= 0 ? "+" : ""}${pct(data.overall.median_change, 1)}` : "–"}
      </div>
      <p className="mb-6 mt-2 text-[15px] text-muted">
        Vergleichsmiete {num(data.overall.median_old, 2)} → {num(data.overall.median_new, 2)} €/m² (Median, {num(data.overall.n)} Wohnungen)
      </p>
      <ValueBars rows={rows} format={(v) => `${v >= 0 ? "+" : ""}${pct(v, 1)}`} color={CATEGORICAL[0]} />
    </Card>
  );
}
