"use client";
import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { DayColumns, StatusStack } from "@/components/charts";
import { Card, ErrorBox, Loading, PageHeader, Stat } from "@/components/ui";
import { api } from "@/lib/api";
import { eur, num, pct } from "@/lib/format";
import type { Status } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function Home() {
  const summary = useApi(api.summary, []);
  const meta = useApi(api.meta, []);
  if (summary.error) return <ErrorBox error={summary.error} />;
  if (!summary.data || !meta.data) return <Loading />;
  const s = summary.data;
  const labels = meta.data.value_labels;
  const statusLabel = Object.fromEntries(meta.data.status.map((o) => [o.key, o.label])) as Record<Status, string>;
  return (
    <>
      {meta.data.data_source !== "real" && (
        <div className="mb-4 rounded-lg border border-unclear/60 bg-unclear/15 p-3 text-sm font-medium">
          DEMO DATA – synthetische Testdaten, keine Ergebnisse.
        </div>
      )}
      <PageHeader
        title="Wie weit liegen Berliner Angebotsmieten über der Mietpreisbremse?"
        lead={`Eigene Erhebung von ${num(s.listings)} Inseraten über ${s.days} Tage, bewertet nach dem Berliner Mietspiegel 2026. Stand ${new Date(s.last_update).toLocaleString("de-DE")}.`}
      />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Erfasste Inserate" value={num(s.listings)} sub={`${num(s.flats)} Wohnungen nach Dublettenabgleich`} />
        <Stat label="Bewertbare reguläre Wohnungen" value={num(s.assessed_regular)} sub="unmöbliert, unbefristet, mit Kaltmiete" />
        <Stat label="Wahrscheinlich über der Grenze" value={pct(s.share_over)} sub="P(Miete > 110 % Vergleichsmiete) ≥ 90 %" />
        <Stat label="Median-Überschreitung" value={eur(s.median_excess)} sub="pro Monat, bei Überschreitung" />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-5">
        <Card
          className="lg:col-span-3"
          title="Einordnung nach Kategorie"
          note="Möblierte und befristete Angebote getrennt, weil dort Zuschläge bzw. Ausnahmen gelten können. Zahl rechts: Anteil wahrscheinlich über Grenze."
        >
          <StatusStack rows={s.categories} statusLabel={statusLabel} />
        </Card>
        <Card className="lg:col-span-2" title="Neue Wohnungen pro Tag" note="Tag 1 enthält den gesamten Bestand zum Start der Erhebung.">
          <DayColumns rows={s.per_day} />
        </Card>
      </div>

      <div className="mt-4 grid gap-4 md:grid-cols-3">
        {[
          { href: "/mietcheck", title: "Eigene Miete prüfen", text: "Adresse, Fläche, Baujahr und Merkmale eingeben – zulässige Höchstmiete in Sekunden." },
          { href: "/karte", title: "Karte", text: "Wo die Überschreitungen konzentriert sind: Bezirke und LOR-Bezirksregionen." },
          { href: "/explorer", title: "Alle Inserate", text: "Filtern, sortieren und jede einzelne Bewertung nachvollziehen." },
        ].map((l) => (
          <Link key={l.href} href={l.href} className="group rounded-xl border border-border bg-surface p-4 transition-colors hover:border-accent">
            <div className="flex items-center justify-between font-medium">
              {l.title}
              <ArrowRight size={16} className="text-muted transition-transform group-hover:translate-x-0.5 group-hover:text-accent" />
            </div>
            <p className="mt-1 text-sm text-muted">{l.text}</p>
          </Link>
        ))}
      </div>

      <details className="mt-4 rounded-xl border border-border bg-surface p-4 text-sm">
        <summary className="cursor-pointer font-medium">Datenqualität</summary>
        {s.collection?.coverage != null && (
          <p className="mt-3">
            <strong>Erfassung</strong> seit {new Date(s.collection.start!).toLocaleString("de-DE")}:{" "}
            {s.collection.gaps.length === 0
              ? `lückenlos (kein Portal länger als ${s.collection.gap_threshold_minutes} min ohne Abruf).`
              : `${pct(s.collection.coverage, 1)} der Zeit abgedeckt; Lücken: ${s.collection.gaps
                  .map((g) => `${g.portal} ${new Date(g.start).toLocaleString("de-DE")} (${num(g.hours, 1)} h)`)
                  .join(", ")}.`}
          </p>
        )}
        <div className="mt-3 grid gap-6 sm:grid-cols-2">
          <div>
            <div className="mb-2 text-xs font-medium text-muted">Genauigkeit der Lagezuordnung</div>
            <table className="w-full">
              <tbody>
                {Object.entries(s.geo_precision).map(([k, v]) => (
                  <tr key={k} className="border-t border-border">
                    <td className="py-1">{labels.geo_precision?.[k] ?? k}</td>
                    <td className="tabular py-1 text-right">{pct(v, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div>
            <div className="mb-2 text-xs font-medium text-muted">Ausgeschlossene Inserate</div>
            <table className="w-full">
              <tbody>
                {Object.entries(s.excluded).map(([k, v]) => (
                  <tr key={k} className="border-t border-border">
                    <td className="py-1">{k}</td>
                    <td className="tabular py-1 text-right">{num(v)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </details>
    </>
  );
}
