"use client";
import Link from "next/link";
import { Histogram, ShareBars } from "@/components/charts";
import { HistorySection } from "@/components/HistorySection";
import { MietspiegelChangeCard, TimeOnMarketCard } from "@/components/MarketSection";
import { ModelSection } from "@/components/ModelSection";
import { Card, ErrorBox, Loading, PageHeader, SectionTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { pct } from "@/lib/format";
import { CATEGORICAL } from "@/lib/palette";
import type { GroupStat } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const HIST_SERIES = [
  { key: "regular", label: "regulär" },
  { key: "furnished", label: "nur möbliert" },
  { key: "furnished_temporary", label: "möbliert + befristet" },
];

const byShare = (rows: GroupStat[]) => [...rows].sort((a, b) => (b.share ?? 0) - (a.share ?? 0));

export default function InsightsPage() {
  const insights = useApi(api.insights, []);
  const model = useApi(api.model, []);
  const history = useApi(api.history, []);
  const market = useApi(api.timeOnMarket, []);
  const change = useApi(api.mietspiegelChange, []);
  if (insights.error) return <ErrorBox error={insights.error} />;
  if (!insights.data) return <Loading />;
  const d = insights.data;
  const note = `Anteil der Wohnungen, die wahrscheinlich über der Grenze liegen. Gezeigt werden Gruppen ab ${d.min_group} Wohnungen.`;
  const landlord = (key: string) => d.landlord.find((g) => g.key === key)?.share ?? null;
  const [pub, priv] = [landlord("public"), landlord("private")];
  const sections = [
    { id: "wer", label: "Wer" },
    { id: "verteilung", label: "Wie weit" },
    { id: "wo", label: "Wo" },
    ...(model.data ? [{ id: "warum", label: "Warum" }] : []),
    ...(history.data ? [{ id: "damals", label: "Seit wann" }] : []),
    ...(market.data || change.data ? [{ id: "markt", label: "Wie lange" }] : []),
  ];
  return (
    <>
      <PageHeader
        title="Wer, wo und warum über der Grenze liegt"
        lead="Die Auswertungen zu den Forschungsfragen. Alle Ergebnisse sind bis zum Ende der Erhebung vorläufig."
      />
      <nav aria-label="Abschnitte" className="sticky top-16 z-20 -mx-[var(--gutter)] -mt-4 flex gap-1.5 overflow-x-auto bg-bg/95 px-[var(--gutter)] py-3 backdrop-blur-lg">
        {sections.map((s) => (
          <a key={s.id} href={`#${s.id}`} className="shrink-0 rounded-lg bg-surface px-3.5 py-2 text-[15px] font-medium hover:bg-subtle">
            {s.label}
          </a>
        ))}
      </nav>

      <div className="-mt-8">
        <SectionTitle
          id="wer"
          title={
            pub !== null && priv !== null
              ? `Landeseigene liegen selten darüber (${pct(pub)}), private Anbieter oft (${pct(priv)})`
              : "Wer liegt über der Grenze?"
          }
        >
          {note}
        </SectionTitle>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Vermietertyp" note="Reguläre Wohnungen">
          <ShareBars rows={byShare(d.landlord)} />
        </Card>
        <Card title="Kategorie" note="Möblierte und befristete Angebote im Vergleich">
          <ShareBars rows={byShare(d.category)} />
        </Card>
        <Card title="Portal" note="Reguläre Wohnungen">
          <ShareBars rows={byShare(d.portal)} />
        </Card>
        <Card title="Wohnungsgröße" note="Reguläre Wohnungen">
          <ShareBars rows={d.size} />
        </Card>
      </div>

      <SectionTitle id="verteilung" title="Möblierte Angebote liegen weit jenseits der erlaubten 1,1">
        Anteil der Wohnungen je Verhältnis von Angebotsmiete zu Vergleichsmiete (Median-Schätzung). Werte ab 4× stehen im letzten
        Abschnitt.
      </SectionTitle>
      <Card>
        <Histogram
          edges={d.histogram.edges}
          series={HIST_SERIES.map((s, i) => ({ label: s.label, counts: d.histogram.counts[s.key] ?? [], color: CATEGORICAL[i] }))}
          marks={[
            { x: 1.1, label: "Mietpreisbremse 1,1×" },
            { x: 1.5, label: "Wucher-Schwelle 1,5×" },
          ]}
        />
        <p className="mt-4 text-sm text-muted">
          Wucher-Schwelle nur als Preisgrenze; Mietwucher (§ 291 StGB) setzt zusätzlich die Ausnutzung einer Zwangslage voraus.
        </p>
      </Card>

      <SectionTitle id="wo" title="Nach Bezirken">
        Reguläre Wohnungen. Kleinere Gebiete zeigt die <Link href="/karte" className="text-ink underline underline-offset-4">Karte</Link>.
      </SectionTitle>
      <Card>
        <ShareBars rows={byShare(d.bezirk)} />
      </Card>

      {model.data && <ModelSection report={model.data} />}
      {model.error && (
        <p className="mt-10 text-base text-muted">Modellbericht fehlt. Er entsteht mit <code>make analyse</code>.</p>
      )}
      {history.data && <HistorySection history={history.data} />}
      {(market.data || change.data) && (
        <>
          <SectionTitle id="markt" title="Verweildauer und neuer Mietspiegel" />
          <div className="grid gap-4 lg:grid-cols-2">
            {market.data && <TimeOnMarketCard data={market.data} />}
            {change.data && <MietspiegelChangeCard data={change.data} />}
          </div>
        </>
      )}
    </>
  );
}
