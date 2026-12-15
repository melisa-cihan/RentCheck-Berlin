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
  const hi = Math.ceil(Math.max(...values) * 1.12);
  const x = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`;
  const cap = p50 !== null ? p50 * capFactor : null;
  const over = cap !== null && asking > cap;
  return (
    <figure className="select-none" aria-label="Miete im Vergleich zur ortsüblichen Vergleichsmiete">
      <div className="relative h-[5.5rem]">
        <div className="absolute inset-x-0 top-[42px] h-0.5 bg-border" />
        {strictLow !== null && strictHigh !== null && (
          <div
            className="absolute top-8 h-6 rounded-md bg-subtle ring-1 ring-inset ring-border"
            style={{ left: x(strictLow), width: `calc(${x(strictHigh)} - ${x(strictLow)})` }}
            title={`strikte Spanne ${num(strictLow, 2)}–${num(strictHigh, 2)} €/m²`}
          />
        )}
        {p10 !== null && p90 !== null && (
          <div
            className="absolute top-8 h-6 rounded-md bg-ink/40"
            style={{ left: x(p10), width: `max(3px, calc(${x(p90)} - ${x(p10)}))` }}
            title={`80 % der Schätzung: ${num(p10, 2)}–${num(p90, 2)} €/m²`}
          />
        )}
        {cap !== null && (
          <div className="absolute top-5 h-11 w-[3px] -translate-x-1/2 rounded-full bg-ink" style={{ left: x(cap) }}>
            <span
              className={`absolute -top-5 whitespace-nowrap text-[13px] font-medium ${(cap - lo) / (hi - lo) > 0.6 ? "right-0" : "left-0"}`}
            >
              Grenze {num(cap, 2)}
            </span>
          </div>
        )}
        <div
          className="absolute top-[33px] h-[22px] w-[22px] -translate-x-1/2 rounded-full ring-4 ring-surface transition-[left] duration-500"
          style={{ left: x(asking), background: over ? STATUS_COLOR.likely_over : STATUS_COLOR.likely_compliant }}
          title={`Angebotsmiete ${num(asking, 2)} €/m²`}
        />
        <span
          className="absolute top-[4.1rem] -translate-x-1/2 whitespace-nowrap text-[13px] font-bold transition-[left] duration-500"
          style={{ left: x(asking) }}
        >
          Miete {num(asking, 2)}
        </span>
      </div>
      <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted">
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-4 rounded-sm bg-subtle ring-1 ring-border" />strikte Spanne (alle Unbekannten offen)</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-4 rounded-sm bg-ink/35" />80 % der Schätzung</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-3 w-0.5 bg-ink" />Mietpreisbremse (110 % Median)</span>
        <span>Angaben in €/m² nettokalt</span>
      </figcaption>
    </figure>
  );
}
