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
  { key: "regular", label: "regular" },
  { key: "furnished", label: "furnished only" },
  { key: "furnished_temporary", label: "furnished + temporary" },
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
  const note = `Share of flats likely over the limit. Groups with at least ${d.min_group} flats are shown.`;
  const landlord = (key: string) => d.landlord.find((g) => g.key === key)?.share ?? null;
  const [pub, priv] = [landlord("public"), landlord("private")];
  const sections = [
    { id: "who", label: "Who" },
    { id: "how-far", label: "How far" },
    { id: "where", label: "Where" },
    ...(model.data ? [{ id: "why", label: "Why" }] : []),
    ...(history.data ? [{ id: "history", label: "Since when" }] : []),
    ...(market.data || change.data ? [{ id: "market", label: "How long" }] : []),
  ];
  return (
    <>
      <PageHeader
        title="Who is over the limit, where and why"
        lead="The analyses behind the research questions. All results are preliminary until the data collection ends."
      />
      <nav aria-label="Sections" className="sticky top-16 z-20 -mx-[var(--gutter)] -mt-4 flex gap-1.5 overflow-x-auto bg-bg/95 px-[var(--gutter)] py-3 backdrop-blur-lg">
        {sections.map((s) => (
          <a key={s.id} href={`#${s.id}`} className="shrink-0 rounded-lg bg-surface px-3.5 py-2 text-[15px] font-medium hover:bg-subtle">
            {s.label}
          </a>
        ))}
      </nav>

      <div className="-mt-8">
        <SectionTitle
          id="who"
          title={
            pub !== null && priv !== null
              ? `State-owned landlords are rarely over the limit (${pct(pub)}), private ones often (${pct(priv)})`
              : "Who is over the limit?"
          }
        >
          {note}
        </SectionTitle>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Landlord type" note="Regular flats">
          <ShareBars rows={byShare(d.landlord)} />
        </Card>
        <Card title="Category" note="Furnished and temporary flats compared">
          <ShareBars rows={byShare(d.category)} />
        </Card>
        <Card title="Portal" note="Regular flats">
          <ShareBars rows={byShare(d.portal)} />
        </Card>
        <Card title="Flat size" note="Regular flats">
          <ShareBars rows={d.size} />
        </Card>
      </div>

      <SectionTitle id="how-far" title="Furnished flats go far beyond the permitted 1.1×">
        Share of flats by ratio of asking rent to comparative rent (median estimate). Values of 4× and more are in the last
        bin.
      </SectionTitle>
      <Card>
        <Histogram
          edges={d.histogram.edges}
          series={HIST_SERIES.map((s, i) => ({ label: s.label, counts: d.histogram.counts[s.key] ?? [], color: CATEGORICAL[i] }))}
          marks={[
            { x: 1.1, label: "Rent brake 1.1×" },
            { x: 1.5, label: "Usury threshold 1.5×" },
          ]}
        />
        <p className="mt-4 text-sm text-muted">
          The usury threshold is only a price limit; rent usury (§ 291 StGB) also requires exploiting a person’s predicament.
        </p>
      </Card>

      <SectionTitle id="where" title="By district">
        Regular flats. Smaller areas are on the <Link href="/map" className="text-ink underline underline-offset-4">map</Link>.
      </SectionTitle>
      <Card>
        <ShareBars rows={byShare(d.bezirk)} />
      </Card>

      {model.data && <ModelSection report={model.data} />}
      {model.error && (
        <p className="mt-10 text-base text-muted">The model report is missing. Create it with <code>make analyse</code>.</p>
      )}
      {history.data && <HistorySection history={history.data} />}
      {(market.data || change.data) && (
        <>
          <SectionTitle id="market" title="Time on market and the new Mietspiegel" />
          <div className="grid gap-4 lg:grid-cols-2">
            {market.data && <TimeOnMarketCard data={market.data} />}
            {change.data && <MietspiegelChangeCard data={change.data} />}
          </div>
        </>
      )}
    </>
  );
}
