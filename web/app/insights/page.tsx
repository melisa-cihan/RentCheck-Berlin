"use client";
import { Histogram, ShareBars } from "@/components/charts";
import { HistorySection } from "@/components/HistorySection";
import { MietspiegelChangeCard, TimeOnMarketCard } from "@/components/MarketSection";
import { ModelSection } from "@/components/ModelSection";
import { Card, ErrorBox, Loading, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { CATEGORICAL } from "@/lib/palette";
import { useApi } from "@/lib/useApi";

const HIST_SERIES = [
  { key: "regular", label: "regulär" },
  { key: "furnished", label: "nur möbliert" },
  { key: "furnished_temporary", label: "möbliert + befristet" },
];

export default function InsightsPage() {
  const insights = useApi(api.insights, []);
  const model = useApi(api.model, []);
  const history = useApi(api.history, []);
  const market = useApi(api.timeOnMarket, []);
  const change = useApi(api.mietspiegelChange, []);
  if (insights.error) return <ErrorBox error={insights.error} />;
  if (!insights.data) return <Loading />;
  const d = insights.data;
  const note = `Anteil wahrscheinlich über der Grenze; Gruppen mit mindestens ${d.min_group} Wohnungen.`;
  return (
    <>
      <PageHeader title="Insights" lead="Für welche Wohnungen und wo die Überschreitungen konzentriert sind." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Kategorie: Schlupfloch Möblierung und Befristung" note={note}>
          <ShareBars rows={d.category} />
        </Card>
        <Card title="Portal (reguläre Wohnungen)" note={note}>
          <ShareBars rows={d.portal} />
        </Card>
        <Card title="Vermietertyp (reguläre Wohnungen)" note={note}>
          <ShareBars rows={d.landlord} />
        </Card>
        <Card title="Wohnungsgröße (reguläre Wohnungen)" note={note}>
          <ShareBars rows={d.size} />
        </Card>
      </div>
      <Card className="mt-4" title="Verteilung: Angebotsmiete im Verhältnis zur Vergleichsmiete" note="Anteil der Wohnungen je Kategorie (Median-Schätzung der Vergleichsmiete); Werte ab 4× im letzten Balken.">
        <Histogram
          edges={d.histogram.edges}
          series={HIST_SERIES.map((s, i) => ({ label: s.label, counts: d.histogram.counts[s.key] ?? [], color: CATEGORICAL[i] }))}
          marks={[
            { x: 1.1, label: "Mietpreisbremse 1,1×" },
            { x: 1.5, label: "Wucher-Schwelle 1,5×" },
          ]}
        />
        <p className="mt-2 text-xs text-muted">
          Wucher-Schwelle nur als Preisgrenze; Mietwucher (§ 291 StGB) setzt zusätzlich die Ausnutzung einer Zwangslage voraus.
        </p>
      </Card>
      <Card className="mt-4" title="Bezirke (reguläre Wohnungen)" note={note}>
        <ShareBars rows={d.bezirk} />
      </Card>
      {history.data && <HistorySection history={history.data} />}
      {(market.data || change.data) && (
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          {change.data && <MietspiegelChangeCard data={change.data} />}
          {market.data && <TimeOnMarketCard data={market.data} />}
        </div>
      )}
      {model.data && <ModelSection report={model.data} />}
      {model.error && (
        <p className="mt-6 text-sm text-muted">Modellbericht fehlt – <code>make model</code> ausführen.</p>
      )}
    </>
  );
}
