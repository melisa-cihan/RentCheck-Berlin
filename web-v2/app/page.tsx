"use client";
import { Check } from "lucide-react";
import Link from "next/link";
import { DayColumns, StatusStack } from "@/components/charts";
import { Facade, Pane, PaneDefs, toHundred } from "@/components/Facade";
import { Hundred } from "@/components/Hundred";
import { QuestionPanels } from "@/components/QuestionPanels";
import { QuickCheck } from "@/components/QuickCheck";
import { type Piece, Scene } from "@/components/Scene";
import { Card, ErrorBox, Loading, SectionTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { date, eur, num, pct } from "@/lib/format";
import { STATUS_ORDER } from "@/lib/palette";
import type { Status } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const PIECES: Piece[] = [
  { shape: "arch", at: "-bottom-28 left-[30%] h-72 w-52 sm:h-80 sm:w-56", turn: 14, light: "35% 28%", depth: 14 },
  { shape: "block", at: "-bottom-40 -left-20 h-72 w-72", turn: -24, light: "10% 40%", depth: 10 },
  { shape: "round", at: "-top-20 left-[54%] hidden h-56 w-56 lg:block", light: "38% 20%", depth: 26 },
  { shape: "pill", at: "-bottom-10 left-[52%] hidden h-72 w-44 lg:block", turn: 38, light: "30% 30%", depth: 20 },
  { shape: "quarter", at: "-right-24 top-16 hidden h-80 w-80 lg:block", turn: 18, light: "25% 30%", depth: 18 },
];

export default function Home() {
  const summary = useApi(api.summary, []);
  const meta = useApi(api.meta, []);
  if (summary.error) return <ErrorBox error={summary.error} />;
  if (meta.error) return <ErrorBox error={meta.error} />;
  if (!summary.data || !meta.data) return <Loading />;
  const s = summary.data;
  const labels = meta.data.value_labels;
  const statusLabel = Object.fromEntries(meta.data.status.map((o) => [o.key, o.label])) as Record<Status, string>;
  const regular = s.categories.find((c) => c.key === "regular")!;
  const counts = toHundred(regular.share);
  return (
    <>
      {meta.data.data_source !== "real" && (
        <div className="mb-4 rounded-2xl bg-unclear/20 p-4 text-[15px] font-medium">
          DEMO DATA – synthetic test data, not results.
        </div>
      )}
      <Scene pieces={PIECES} className="mt-3">
        <div className="mx-auto grid max-w-[80rem] items-center gap-x-16 gap-y-10 px-[var(--gutter)] pb-16 pt-14 sm:pb-24 sm:pt-20 lg:min-h-[43rem] lg:grid-cols-[minmax(0,1fr)_minmax(0,27rem)]">
        <div>
          <h1 className="text-[2.75rem] font-semibold leading-[1.02] tracking-tight sm:text-7xl">Is your rent too high?</h1>
          <p className="mt-6 max-w-lg lead text-lg text-deep/80 sm:text-xl">
            RentCheck calculates the highest rent a landlord may ask for a Berlin flat, based on the official rent index
            (Mietspiegel 2026) and the rent brake (Mietpreisbremse).
          </p>
          <ul className="mt-8 space-y-3">
            {[
              "Maximum rent for the exact address",
              "How certain the result is when details are missing",
              `Built on ${num(s.flats)} advertised flats`,
            ].map((text) => (
              <li key={text} className="flex items-center gap-3">
                <Check size={18} strokeWidth={2.5} className="shrink-0" aria-hidden /> {text}
              </li>
            ))}
          </ul>
        </div>
        <QuickCheck />
        </div>
      </Scene>

      <Hundred
        counts={counts}
        quantiles={s.ratio_quantiles}
        statusLabel={statusLabel}
        note={
          <>
            One column stands for one in 100 regular flats. Based on {num(s.assessed_regular)} assessable, unfurnished,
            permanent flats. As of {date(s.last_update)}.
          </>
        }
      />
      <section className="facade wide mt-3 panel rounded-[2rem] py-14 sm:py-20">
        <PaneDefs />
        <div className="mx-auto max-w-[80rem] px-[var(--gutter)]">
        <h2 className="max-w-3xl text-3xl font-semibold leading-tight tracking-tight sm:text-5xl sm:leading-[1.08]">
          {counts.likely_over} out of 100 assessed flats are likely over the legal limit
        </h2>
        <div className="mt-12">
          <Facade
            counts={counts}
            label={`Facade with 100 windows: ${STATUS_ORDER.map((c) => `${counts[c]} ${statusLabel[c]}`).join(", ")}`}
          />
        </div>
        <div className="mt-6 flex flex-wrap gap-x-10 gap-y-3">
          {STATUS_ORDER.map((c) => (
            <Link key={c} href={`/explorer?category=regular&status=${c}`} className="group flex items-center gap-3 rounded">
              <svg viewBox="-1 -1 36 58" className="h-8" aria-hidden><Pane status={c} /></svg>
              <span className="tabular text-2xl font-semibold">{counts[c]}</span>
              <span className="text-[15px] underline-offset-4 group-hover:underline">{statusLabel[c]}</span>
            </Link>
          ))}
        </div>
        <p className="mt-4 text-sm opacity-75">
          One window stands for one in 100 regular flats. Based on {num(s.assessed_regular)} assessable, unfurnished,
          permanent flats. As of {date(s.last_update)}.
        </p>
        </div>
      </section>

      <dl className="my-14 grid gap-8 border-y border-border py-10 sm:grid-cols-3">
        {[
          { value: eur(s.median_excess), text: "per month above the limit, median of the flats that are likely over it" },
          { value: num(s.listings), text: `listings collected in ${num(s.days)} days, covering ${num(s.flats)} different flats` },
          { value: `${num(s.median_ratio, 2)}×`, text: "the local comparative rent is what the median regular flat costs; 1.1× is allowed" },
        ].map((k) => (
          <div key={k.text} className="flex flex-col-reverse justify-end">
            <dt className="mt-2 max-w-xs text-base text-muted">{k.text}</dt>
            <dd className="tabular text-5xl font-semibold tracking-tight">{k.value}</dd>
          </div>
        ))}
      </dl>

      <SectionTitle title="What the market shows" />
      <QuestionPanels />

      <SectionTitle title="Furnished and temporary flats are over the limit even more often" />
      <div className="grid gap-4 lg:grid-cols-5">
        <Card
          className="lg:col-span-3"
          title="Assessment by category"
          note="Shown separately because furniture surcharges and exemptions for temporary lets may apply. Right: share likely over the limit."
        >
          <StatusStack rows={s.categories} statusLabel={statusLabel} />
        </Card>
        <Card className="lg:col-span-2" title="New flats per day" note="Day 1 contains everything already online when the collection started.">
          <DayColumns rows={s.per_day} />
        </Card>
      </div>

      <details className="mt-4 rounded-[1.75rem] bg-surface p-5 text-[15px] sm:p-7">
        <summary className="cursor-pointer text-xl font-semibold tracking-tight">How complete are the data?</summary>
        {s.collection?.coverage != null && (
          <p className="mt-3">
            <strong>Collected</strong> since {new Date(s.collection.start!).toLocaleString("en-GB")}:{" "}
            {s.collection.gaps.length === 0
              ? `no gaps (no portal went more than ${s.collection.gap_threshold_minutes} min without a visit).`
              : `${pct(s.collection.coverage, 1)} of the time covered; gaps: ${s.collection.gaps
                  .map((g) => `${g.portal} ${new Date(g.start).toLocaleString("en-GB")} (${num(g.hours, 1)} h)`)
                  .join(", ")}.`}
          </p>
        )}
        <div className="mt-3 grid gap-6 sm:grid-cols-2">
          <div>
            <div className="mb-2 text-sm font-semibold">Precision of the location match</div>
            <table className="w-full">
              <tbody>
                {Object.entries(s.geo_precision).map(([k, v]) => (
                  <tr key={k} className="border-t border-border">
                    <td className="py-2">{labels.geo_precision?.[k] ?? k}</td>
                    <td className="tabular py-2 text-right">{pct(v, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div>
            <div className="mb-2 text-sm font-semibold">Excluded listings</div>
            <table className="w-full">
              <tbody>
                {Object.entries(s.excluded).map(([k, v]) => (
                  <tr key={k} className="border-t border-border">
                    <td className="py-2">{k}</td>
                    <td className="tabular py-2 text-right">{num(v)}</td>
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
