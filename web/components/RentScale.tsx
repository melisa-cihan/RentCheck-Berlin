"use client";
// One €/m² axis: strict comparative-rent interval, 80 % band of the estimate, cap and asking rent.
import { num } from "@/lib/format";
import { STATUS_COLOR } from "@/lib/palette";

interface Props {
  asking: number;
  strictLow: number | null;
  strictHigh: number | null;
  p10: number | null;
  p50: number | null;
  p90: number | null;
  capFactor?: number;
}

export function RentScale({ asking, strictLow, strictHigh, p10, p50, p90, capFactor = 1.1 }: Props) {
  const values = [asking, strictLow, strictHigh, p90 && p90 * capFactor].filter(
    (v): v is number => typeof v === "number",
  );
  const lo = Math.floor(Math.min(...values) * 0.9);
  const hi = Math.ceil(Math.max(...values) * 1.05);
  const x = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`;
  const cap = p50 !== null ? p50 * capFactor : null;
  const over = cap !== null && asking > cap;
  return (
    <figure className="select-none" aria-label="Miete im Vergleich zur ortsüblichen Vergleichsmiete">
      <div className="relative h-16">
        <div className="absolute inset-x-0 top-7 h-px bg-border" />
        {strictLow !== null && strictHigh !== null && (
          <div
            className="absolute top-5 h-5 rounded bg-subtle ring-1 ring-border"
            style={{ left: x(strictLow), width: `calc(${x(strictHigh)} - ${x(strictLow)})` }}
            title={`strikte Spanne ${num(strictLow, 2)}–${num(strictHigh, 2)} €/m²`}
          />
        )}
        {p10 !== null && p90 !== null && (
          <div
            className="absolute top-5 h-5 rounded bg-accent/35"
            style={{ left: x(p10), width: `max(3px, calc(${x(p90)} - ${x(p10)}))` }}
            title={`80 % der Schätzung: ${num(p10, 2)}–${num(p90, 2)} €/m²`}
          />
        )}
        {cap !== null && (
          <div className="absolute top-2 h-11 w-0.5 bg-ink" style={{ left: x(cap) }}>
            <span className="absolute -top-0.5 left-1.5 whitespace-nowrap text-[11px] font-medium">
              Grenze {num(cap, 2)}
            </span>
          </div>
        )}
        <div
          className="absolute top-[22px] h-3.5 w-3.5 -translate-x-1/2 rounded-full ring-2 ring-surface"
          style={{ left: x(asking), background: over ? STATUS_COLOR.likely_over : STATUS_COLOR.likely_compliant }}
          title={`Angebotsmiete ${num(asking, 2)} €/m²`}
        />
        <span
          className="absolute top-11 -translate-x-1/2 whitespace-nowrap text-[11px] font-semibold"
          style={{ left: x(asking) }}
        >
          Miete {num(asking, 2)}
        </span>
      </div>
      <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-4 rounded-sm bg-subtle ring-1 ring-border" />strikte Spanne (alle Unbekannten offen)</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-4 rounded-sm bg-accent/35" />80 % der Schätzung</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-3 w-0.5 bg-ink" />Mietpreisbremse (110 % Median)</span>
        <span>Angaben in €/m² nettokalt</span>
      </figcaption>
    </figure>
  );
}
