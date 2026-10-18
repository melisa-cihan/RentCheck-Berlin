"use client";
// Everything about one flat: estimate, all column groups, Orientierungshilfe features, duplicates.
import { ExternalLink, Minus, Plus } from "lucide-react";
import { RentScale } from "@/components/RentScale";
import { Drawer, ErrorBox, Loading, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import { date, eur, formatCell, num, pct } from "@/lib/format";
import type { Meta, Row } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export function ListingDetail({ row, meta, onClose }: { row: Row | null; meta: Meta; onClose: () => void }) {
  return (
    <Drawer
      open={row !== null}
      onClose={onClose}
      title={
        row && (
          <>
            <StatusBadge status={row.prob_class} label={meta.value_labels.prob_class[row.prob_class]} />
            <h2 className="mt-1.5 line-clamp-2 font-semibold">{String(row.title ?? "Inserat")}</h2>
            <p className="text-xs text-muted">
              {[row.street, row.plz, row.ortsteil, row.bezirk].filter(Boolean).join(" · ")}
            </p>
          </>
        )
      }
    >
      {row && <DetailBody key={`${row.portal}-${row.listing_id}`} row={row} meta={meta} />}
    </Drawer>
  );
}

function DetailBody({ row, meta }: { row: Row; meta: Meta }) {
  const detail = useApi(() => api.listing(row.portal, row.listing_id), [row.portal, row.listing_id]);
  const n = (key: string) => (typeof row[key] === "number" ? (row[key] as number) : null);
  return (
    <div className="space-y-6 text-sm">
      <div className="grid grid-cols-2 gap-3">
        <Metric label="Kaltmiete" value={eur(n("rent_cold"))} sub={`${num(n("eur_m2"), 2)} €/m²`} />
        <Metric label="P(über Grenze)" value={pct(n("p_over_cap"))} sub={`${num(n("ratio_p50"), 2)}× Vergleichsmiete`} />
        <Metric label="Vergleichsmiete (Median)" value={`${num(n("ovm_p50"), 2)} €/m²`} sub={`80 %: ${num(n("ovm_p10"), 2)}–${num(n("ovm_p90"), 2)}`} />
        <Metric label="Überschreitung (Median)" value={`${eur(n("excess_p50"))} / Monat`} sub={formatCell({ key: "severity", label: "", kind: "text", digits: 0, unit: "" }, row.severity, meta.value_labels)} />
      </div>
      {n("eur_m2") !== null && (
        <RentScale
          asking={n("eur_m2")!}
          strictLow={n("ovm_low")}
          strictHigh={n("ovm_high")}
          p10={n("ovm_p10")}
          p50={n("ovm_p50")}
          p90={n("ovm_p90")}
        />
      )}
      <a
        href={String(row.url)}
        target="_blank"
        rel="noreferrer"
        className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-white hover:opacity-90"
      >
        Inserat auf {meta.value_labels.portal[row.portal] ?? row.portal} öffnen <ExternalLink size={14} />
      </a>

      {Object.entries(meta.groups).map(([name, columns]) => (
        <section key={name}>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">{name}</h3>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5">
            {columns.map((c) => (
              <div key={c.key} className="flex justify-between gap-2 border-b border-border/60 py-0.5">
                <dt className="text-muted">{c.label}</dt>
                <dd className="tabular truncate text-right" title={String(row[c.key] ?? "")}>
                  {formatCell(c, row[c.key], meta.value_labels)}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      ))}

      <section>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
          Merkmale der Orientierungshilfe aus dem Inseratstext
        </h3>
        {detail.error && <ErrorBox error={detail.error} />}
        {detail.loading && <Loading label="Lade Merkmale …" />}
        {detail.data && detail.data.features.length === 0 && (
          <p className="text-muted">Keine Merkmale erkannt – alle bleiben unbekannt (breitere Spanne).</p>
        )}
        {detail.data && detail.data.features.length > 0 && (
          <ul className="space-y-1">
            {detail.data.features.map((f) => {
              const raises = (f.sign === "plus") === f.present;
              return (
                <li key={f.id} className="flex items-start gap-2">
                  <span className={raises ? "mt-0.5 text-accent" : "mt-0.5 text-muted"} aria-hidden>
                    {raises ? <Plus size={14} /> : <Minus size={14} />}
                  </span>
                  <span>
                    {f.present ? "" : "nicht: "}
                    {f.text} <span className="text-xs text-muted">({f.group}, {f.sign === "plus" ? "wohnwerterhöhend" : "wohnwertmindernd"})</span>
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {detail.data && detail.data.duplicates.length > 1 && (
        <section>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
            Dieselbe Wohnung in {detail.data.duplicates.length} Inseraten
          </h3>
          <ul className="space-y-1">
            {detail.data.duplicates.map((d) => (
              <li key={`${d.portal}-${d.listing_id}`} className="flex justify-between gap-2">
                <a href={d.url} target="_blank" rel="noreferrer" className="text-accent hover:underline">
                  {meta.value_labels.portal[d.portal] ?? d.portal}
                </a>
                <span className="tabular text-muted">
                  {eur(d.rent_cold)} · {date(d.first_seen)}–{date(d.last_seen)}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function Metric({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-lg bg-subtle p-3">
      <div className="text-xs text-muted">{label}</div>
      <div className="tabular text-lg font-semibold">{value}</div>
      {sub && <div className="text-xs text-muted">{sub}</div>}
    </div>
  );
}
