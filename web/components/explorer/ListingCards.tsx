"use client";
// Card grid: the key facts of each flat at a glance; a click opens the full detail.
import { StatusBadge } from "@/components/ui";
import { eur, eurM2, num, pct } from "@/lib/format";
import { STATUS_COLOR } from "@/lib/palette";
import type { Meta, Row } from "@/lib/types";

export function ListingCards({ rows, meta, onOpen }: { rows: Row[]; meta: Meta; onOpen: (row: Row) => void }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {rows.map((row) => {
        const p = row.p_over_cap as number | null;
        return (
          <button
            key={`${row.portal}-${row.listing_id}`}
            type="button"
            onClick={() => onOpen(row)}
            className="flex min-w-0 flex-col rounded-2xl border border-border p-6 text-left transition-colors hover:border-ink"
          >
            <StatusBadge status={row.prob_class} label={meta.value_labels.prob_class[row.prob_class]} />
            <div className="tabular mt-4 flex flex-wrap items-baseline gap-x-3">
              <span className="text-4xl font-semibold tracking-tight">{eur(row.rent_cold as number)}</span>
              <span className="text-[15px] text-muted">{eurM2(row.eur_m2 as number)}</span>
            </div>
            <div className="tabular mt-1 text-base">
              {num(row.area_m2 as number)} m², {num(row.rooms as number, 1)} rooms, {meta.value_labels.category[String(row.category)]}
            </div>
            <div className="mt-3 line-clamp-2 text-[15px] text-muted">{String(row.title ?? "")}</div>
            <div className="mt-auto w-full pt-5">
              <div className="truncate text-[15px] font-medium">{[row.street, row.ortsteil ?? row.bezirk].filter(Boolean).join(", ") || "Location unknown"}</div>
              <div className="mt-2 h-2 rounded-full bg-border/60">
                <div className="h-full rounded-full" style={{ width: `${(p ?? 0) * 100}%`, background: STATUS_COLOR[row.prob_class] }} />
              </div>
              <div className="tabular mt-1.5 flex justify-between gap-2 text-sm text-muted">
                <span>{pct(p)} over the limit</span>
                <span>{num(row.ratio_p50 as number, 2)}× comparative rent</span>
              </div>
            </div>
          </button>
        );
      })}
    </div>
  );
}
