"use client";
// Table with pinned columns plus one column group: all data reachable without wide scrolling.
import clsx from "clsx";
import { ArrowDown, ArrowUp, ExternalLink } from "lucide-react";
import { ProbabilityBar, StatusBadge } from "@/components/ui";
import { formatCell } from "@/lib/format";
import type { Column, Meta, Row } from "@/lib/types";

const NUMERIC = new Set(["number", "money", "percent"]);

interface Props {
  rows: Row[];
  columns: Column[];
  meta: Meta;
  sort: string;
  order: "asc" | "desc";
  onSort: (key: string) => void;
  onOpen: (row: Row) => void;
}

export function ListingTable({ rows, columns, meta, sort, order, onSort, onOpen }: Props) {
  const pinned = new Set(meta.pinned.map((c) => c.key));
  return (
    <div className="overflow-x-auto rounded-xl border border-border bg-surface">
      <table className="w-full border-collapse text-sm">
        <thead className="bg-subtle text-left text-xs text-muted">
          <tr>
            {columns.map((c, i) => (
              <th
                key={c.key}
                scope="col"
                aria-sort={sort === c.key ? (order === "asc" ? "ascending" : "descending") : undefined}
                className={clsx(
                  "whitespace-nowrap px-3 py-2 font-medium",
                  NUMERIC.has(c.kind) && "text-right",
                  pinned.has(c.key) && i === 0 && "sticky left-0 z-10 bg-subtle",
                )}
              >
                {c.kind === "link" ? (
                  c.label
                ) : (
                  <button type="button" onClick={() => onSort(c.key)} className="inline-flex items-center gap-1 hover:text-ink">
                    {c.label}
                    {c.unit && c.kind !== "money" && <span className="font-normal opacity-70">({c.unit})</span>}
                    {sort === c.key && (order === "asc" ? <ArrowUp size={12} /> : <ArrowDown size={12} />)}
                  </button>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={`${row.portal}-${row.listing_id}`}
              onClick={() => onOpen(row)}
              onKeyDown={(e) => e.key === "Enter" && onOpen(row)}
              tabIndex={0}
              className="group cursor-pointer border-t border-border hover:bg-subtle/70 focus:bg-subtle/70 focus:outline-none"
            >
              {columns.map((c, i) => (
                <td
                  key={c.key}
                  className={clsx(
                    "whitespace-nowrap px-3 py-2",
                    NUMERIC.has(c.kind) && "tabular text-right",
                    i === 0 && "sticky left-0 bg-surface group-hover:bg-subtle",
                    c.key === "title" && "max-w-[18rem] truncate",
                  )}
                  title={c.key === "title" ? String(row.title ?? "") : undefined}
                >
                  <Cell column={c} row={row} meta={meta} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Cell({ column, row, meta }: { column: Column; row: Row; meta: Meta }) {
  const value = row[column.key];
  if (column.kind === "link")
    return (
      <a
        href={String(value)}
        target="_blank"
        rel="noreferrer"
        onClick={(e) => e.stopPropagation()}
        className="inline-flex items-center gap-1 text-accent hover:underline"
        aria-label="Inserat öffnen"
      >
        {meta.value_labels.portal[row.portal]?.split(" ")[0] ?? row.portal} <ExternalLink size={12} />
      </a>
    );
  if (column.kind === "status") {
    const option = meta.status.find((o) => o.key === row.prob_class);
    return <StatusBadge status={row.prob_class} label={option?.short ?? row.prob_class} title={option?.label} />;
  }
  if (column.kind === "percent") return <ProbabilityBar value={value as number | null} />;
  // Units stand in the header; money keeps its € sign.
  return <>{formatCell({ ...column, unit: "" }, value, meta.value_labels)}</>;
}
