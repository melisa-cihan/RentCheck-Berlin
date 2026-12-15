"use client";
import clsx from "clsx";
import { ArrowRight } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useTheme } from "next-themes";
import { useEffect, useMemo, useState } from "react";
import { Card, Chips, ErrorBox, Loading, PageHeader, Segmented } from "@/components/ui";
import { api } from "@/lib/api";
import { num, pct } from "@/lib/format";
import { domain, type Measure, NO_DATA, ramp } from "@/lib/palette";
import { useApi } from "@/lib/useApi";

const ChoroplethMap = dynamic(() => import("@/components/ChoroplethMap"), {
  ssr: false,
  loading: () => <Loading label="Lade Karte …" />,
});

type Level = "bezirk" | "bezirksregion";
const MEASURES: { key: Measure; label: string }[] = [
  { key: "share", label: "Anteil über Grenze" },
  { key: "ratio", label: "Median Miete / Vergleichsmiete" },
];

export default function MapPage() {
  const meta = useApi(api.meta, []);
  const { resolvedTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const [level, setLevel] = useState<Level>("bezirk");
  const [measure, setMeasure] = useState<Measure>("share");
  const [category, setCategory] = useState<string[]>(["regular"]);
  const [selected, setSelected] = useState<string | null>(null);
  const map = useApi(() => api.map(level, category.length ? category : ["regular"]), [level, category.join()]);

  const ranked = useMemo(
    () =>
      (map.data?.geojson.features ?? [])
        .map((f) => f.properties)
        .filter((p) => p[measure] !== null)
        .sort((a, b) => (b[measure] ?? 0) - (a[measure] ?? 0)),
    [map.data, measure],
  );
  const covered = ranked.length;
  const total = map.data?.geojson.features.length ?? 0;
  const area = map.data?.geojson.features.find((f) => f.properties.id === selected)?.properties;
  const range = useMemo(() => domain(ranked.map((p) => p[measure] as number)), [ranked, measure]);
  const [lo, hi] = range;
  const top = [...ranked].sort((a, b) => (b.share ?? 0) - (a.share ?? 0))[0];
  const headline = top ? `${top.name} hat den höchsten Anteil: ${pct(top.share)}` : "Wo liegt Berlin über der Grenze?";
  const show = (p: { share: number | null; ratio: number | null }) => (measure === "share" ? pct(p.share) : `${num(p.ratio, 2)}×`);
  const fill = (value: number | null) => (value === null ? 0 : Math.max(4, ((value - lo) / (hi - lo)) * 100));

  return (
    <>
      <PageHeader title={headline} lead="Anteil der Wohnungen, die wahrscheinlich über der Mietpreisbremse liegen. Gebiet anklicken für Details." />
      <div className="mb-6 flex flex-wrap items-end gap-x-6 gap-y-4">
        <Segmented
          label="Ebene"
          value={level}
          onChange={(v) => {
            setLevel(v);
            setSelected(null);
          }}
          options={[
            { key: "bezirk", label: "Bezirke (12)" },
            { key: "bezirksregion", label: "Bezirksregionen (143)" },
          ]}
        />
        <Segmented label="Kennzahl" value={measure} onChange={setMeasure} options={MEASURES} />
        {meta.data && <Chips label="Kategorie" options={meta.data.categories} value={category} onChange={setCategory} />}
      </div>

      {map.error && <ErrorBox error={map.error} />}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="relative">
          {map.data ? (
            <ChoroplethMap data={map.data} measure={measure} range={range} selected={selected} onSelect={setSelected} />
          ) : (
            <Loading label="Lade Karte …" />
          )}
          <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
            <span className="font-semibold">{MEASURES.find((m) => m.key === measure)?.label}</span>
            <span className="tabular flex items-center gap-2.5">
              {measure === "share" ? pct(lo) : `${num(lo, 1)}×`}
              <span className="flex h-3.5 w-52 overflow-hidden rounded-md" aria-hidden>
                {ramp(mounted && resolvedTheme === "dark").map((c) => (
                  <span key={c} className="flex-1" style={{ background: c }} />
                ))}
              </span>
              {measure === "share" ? pct(hi) : `${num(hi, 1)}×`}
            </span>
            <span className="flex items-center gap-2 text-muted">
              <span className="h-3.5 w-3.5 rounded" style={{ background: NO_DATA }} aria-hidden /> weniger als{" "}
              {map.data?.min_flats ?? 8} Wohnungen
            </span>
          </div>
        </div>

        <div className="space-y-4">
          {area && (
            <div className="rounded-2xl bg-ink p-6 text-bg">
              <h2 className="text-2xl font-semibold tracking-tight">{area.name}</h2>
              {area.share === null ? (
                <p className="mt-2">Zu wenige Daten ({area.n} Wohnungen).</p>
              ) : (
                <>
                  <div className="tabular mt-3 text-6xl font-semibold tracking-tight leading-none">{pct(area.share)}</div>
                  <p className="mt-2 text-[15px]">
                    wahrscheinlich über der Grenze. Mittlere Wohnung: {num(area.ratio, 2)}× Vergleichsmiete ({num(area.n)}{" "}
                    Wohnungen).
                  </p>
                </>
              )}
              {level === "bezirk" && (
                <Link
                  href={`/explorer?bezirk=${encodeURIComponent(area.name)}${category.map((c) => `&category=${c}`).join("")}`}
                  className="mt-5 inline-flex h-11 items-center gap-2 rounded-lg bg-bg px-5 font-medium text-ink hover:opacity-85"
                >
                  Wohnungen ansehen <ArrowRight size={17} />
                </Link>
              )}
            </div>
          )}
          <Card title="Rangfolge" note={`${covered} von ${total} Gebieten mit mindestens ${map.data?.min_flats ?? 8} bewertbaren Wohnungen.`}>
            <ol className="-mx-2 max-h-[30rem] space-y-0.5 overflow-y-auto">
              {ranked.map((p) => (
                <li key={p.id}>
                  <button
                    type="button"
                    aria-pressed={selected === p.id}
                    onClick={() => setSelected(p.id)}
                    className={clsx("tabular w-full rounded-xl px-2 py-2 text-left text-[15px] hover:bg-subtle", selected === p.id && "bg-subtle font-semibold")}
                  >
                    <span className="flex justify-between gap-3">
                      <span className="truncate">{p.name}</span>
                      <strong>{show(p)}</strong>
                    </span>
                    <span className="mt-1 block h-1.5 rounded-full bg-border/60">
                      <span className="block h-full rounded-full bg-over transition-[width] duration-500" style={{ width: `${fill(p[measure])}%` }} />
                    </span>
                  </button>
                </li>
              ))}
            </ol>
          </Card>
        </div>
      </div>
    </>
  );
}
