"use client";
// Card grid: the key facts of each flat at a glance; a click opens the full detail.
import { ProbabilityBar, StatusBadge } from "@/components/ui";
import { eur, num } from "@/lib/format";
import type { Meta, Row } from "@/lib/types";

export function ListingCards({ rows, meta, onOpen }: { rows: Row[]; meta: Meta; onOpen: (row: Row) => void }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {rows.map((row) => (
        <button
          key={`${row.portal}-${row.listing_id}`}
          type="button"
          onClick={() => onOpen(row)}
          className="flex flex-col gap-2 rounded-xl border border-border bg-surface p-4 text-left transition-colors hover:border-accent"
        >
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="truncate font-medium">{row.bezirk ?? "–"}</div>
              <div className="truncate text-xs text-muted">{[row.ortsteil, row.street].filter(Boolean).join(" · ")}</div>
            </div>
            <StatusBadge status={row.prob_class} label={meta.value_labels.prob_class[row.prob_class]} compact />
          </div>
          <div className="line-clamp-2 text-sm text-muted">{String(row.title ?? "")}</div>
          <div className="tabular flex flex-wrap gap-x-3 text-sm">
            <span className="font-semibold">{eur(row.rent_cold as number)}</span>
            <span>{num(row.area_m2 as number)} m²</span>
            <span>{num(row.rooms as number, 1)} Zi.</span>
            <span className="text-muted">{num(row.eur_m2 as number, 2)} €/m²</span>
          </div>
          <div className="mt-auto flex items-center justify-between gap-2 border-t border-border pt-2 text-xs">
            <ProbabilityBar value={row.p_over_cap as number | null} />
            <span className="tabular text-muted">
              {num(row.ratio_p50 as number, 2)}× · {meta.value_labels.category[String(row.category)]}
            </span>
          </div>
        </button>
      ))}
    </div>
  );
}
