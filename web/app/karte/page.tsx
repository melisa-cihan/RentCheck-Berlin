"use client";
import clsx from "clsx";
import { ArrowRight } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useMemo, useState } from "react";
import { Card, Chips, ErrorBox, Loading, PageHeader, Segmented } from "@/components/ui";
import { api } from "@/lib/api";
import { num, pct } from "@/lib/format";
import { BLUE_RAMP, domain, type Measure, NO_DATA } from "@/lib/palette";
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

  return (
    <>
      <PageHeader title="Karte: Überschreitungen nach Gebiet" lead="Wo bieten Vermieter besonders häufig über der Mietpreisbremse an? Fläche anklicken für Details." />
      <div className="mb-4 flex flex-wrap items-end gap-4">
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
      <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
        <div className="relative">
          {map.data ? (
            <ChoroplethMap data={map.data} measure={measure} range={range} selected={selected} onSelect={setSelected} />
          ) : (
            <Loading label="Lade Karte …" />
          )}
          <div className="pointer-events-none absolute bottom-3 left-3 rounded-lg border border-border bg-surface/90 p-2.5 text-xs shadow backdrop-blur">
            <div className="mb-1 font-medium">{MEASURES.find((m) => m.key === measure)?.label}</div>
            <div className="flex h-2.5 w-44 overflow-hidden rounded-sm">
              {BLUE_RAMP.map((c) => (
                <div key={c} className="flex-1" style={{ background: c }} />
              ))}
            </div>
            <div className="mt-0.5 flex justify-between text-muted">
              <span>{measure === "share" ? pct(lo) : `${num(lo, 1)}×`}</span>
              <span>{measure === "share" ? pct(hi) : `${num(hi, 1)}×`}</span>
            </div>
            <div className="mt-1 flex items-center gap-1.5 text-muted">
              <span className="h-2.5 w-2.5 rounded-sm" style={{ background: NO_DATA }} /> weniger als {map.data?.min_flats ?? 8} Wohnungen
            </div>
          </div>
        </div>

        <div className="space-y-4">
          {area && (
            <Card title={area.name}>
              {area.share === null ? (
                <p className="text-sm text-muted">Zu wenige Daten ({area.n} Wohnungen).</p>
              ) : (
                <dl className="tabular space-y-1 text-sm">
                  <div className="flex justify-between"><dt className="text-muted">wahrscheinlich über Grenze</dt><dd className="font-semibold">{pct(area.share)}</dd></div>
                  <div className="flex justify-between"><dt className="text-muted">Median Miete/Vergleichsmiete</dt><dd>{num(area.ratio, 2)}×</dd></div>
                  <div className="flex justify-between"><dt className="text-muted">Wohnungen</dt><dd>{num(area.n)}</dd></div>
                </dl>
              )}
              {level === "bezirk" && (
                <Link
                  href={`/explorer?bezirk=${encodeURIComponent(area.name)}${category.map((c) => `&category=${c}`).join("")}`}
                  className="mt-3 inline-flex items-center gap-1 text-sm text-accent hover:underline"
                >
                  Wohnungen im Explorer <ArrowRight size={14} />
                </Link>
              )}
            </Card>
          )}
          <Card title="Rangfolge" note={`${covered} von ${total} Gebieten mit mindestens ${map.data?.min_flats ?? 8} bewertbaren Wohnungen.`}>
            <ol className="max-h-[26rem] space-y-0.5 overflow-y-auto pr-1 text-sm">
              {ranked.map((p, i) => (
                <li key={p.id}>
                  <button
                    type="button"
                    onClick={() => setSelected(p.id)}
                    className={clsx(
                      "tabular grid w-full grid-cols-[1.5rem_1fr_auto] gap-2 rounded px-1.5 py-1 text-left hover:bg-subtle",
                      selected === p.id && "bg-subtle font-medium",
                    )}
                  >
                    <span className="text-muted">{i + 1}</span>
                    <span className="truncate">{p.name}</span>
                    <span>{measure === "share" ? pct(p.share) : `${num(p.ratio, 2)}×`}</span>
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
