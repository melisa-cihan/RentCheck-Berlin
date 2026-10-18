"use client";
import clsx from "clsx";
import { AlertTriangle, Check, CircleHelp, Info, Loader2 } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { RentScale } from "@/components/RentScale";
import { Card, ErrorBox, Loading, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { eur, num, pct } from "@/lib/format";
import { STATUS_COLOR } from "@/lib/palette";
import type { CheckRequest, CheckResult, FeatureGroup } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const DEFAULTS: CheckRequest = {
  street: "Holzmannstraße",
  number: "10",
  plz: "12099",
  area_m2: 60,
  year_built: 1910,
  rent_cold: 950,
  energy_kwh: null,
  full_equipment: true,
  features: {},
  others_absent: false,
};

const PRECISION: Record<string, string> = {
  address: "exakte Adresse",
  street: "Straße (mehrere Wohnlagen möglich)",
  plz: "nur PLZ",
  none: "nicht gefunden – alle Wohnlagen möglich",
};

export default function RentCheckPage() {
  const groups = useApi(api.features, []);
  const [form, setForm] = useState<CheckRequest>(DEFAULTS);
  const [result, setResult] = useState<CheckResult | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [busy, setBusy] = useState(false);
  const set = <K extends keyof CheckRequest>(key: K, value: CheckRequest[K]) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setResult(await api.check(form));
    } catch (err) {
      setError(err as Error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Mietcheck: Was ist die zulässige Miete?"
        lead="Orientierung nach Berliner Mietspiegel 2026 und Mietpreisbremse (§ 556d BGB). Keine Rechtsberatung – im Zweifel an eine Mieterberatung wenden."
      />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_26rem]">
        <form onSubmit={submit} className="space-y-4">
          <Card title="Wohnung">
            <div className="grid grid-cols-6 gap-3">
              <Field label="Straße" className="col-span-6 sm:col-span-3">
                <input required value={form.street} onChange={(e) => set("street", e.target.value)} className={INPUT} />
              </Field>
              <Field label="Hausnr." className="col-span-2 sm:col-span-1">
                <input value={form.number} onChange={(e) => set("number", e.target.value)} className={INPUT} />
              </Field>
              <Field label="PLZ" className="col-span-4 sm:col-span-2">
                <input inputMode="numeric" pattern="1[0-4][0-9]{3}" value={form.plz} onChange={(e) => set("plz", e.target.value)} className={INPUT} />
              </Field>
              <NumberField label="Wohnfläche (m²)" value={form.area_m2} min={10} max={500} onChange={(v) => set("area_m2", v)} />
              <NumberField label="Baujahr" value={form.year_built} min={1800} max={2030} step={1} onChange={(v) => set("year_built", v)} />
              <NumberField label="Nettokaltmiete (€/Monat)" value={form.rent_cold} min={1} max={20000} onChange={(v) => set("rent_cold", v)} />
              <Field label="Energiekennwert kWh/(m²·a), optional" className="col-span-6 sm:col-span-3">
                <input
                  type="number"
                  min={0}
                  max={1000}
                  value={form.energy_kwh ?? ""}
                  onChange={(e) => set("energy_kwh", e.target.value ? Number(e.target.value) : null)}
                  className={INPUT}
                />
              </Field>
              <label className="col-span-6 flex items-center gap-2 text-sm sm:col-span-3 sm:mt-6">
                <input type="checkbox" checked={form.full_equipment} onChange={(e) => set("full_equipment", e.target.checked)} />
                Sammelheizung, Bad und WC in der Wohnung
              </label>
            </div>
          </Card>

          <Card
            title="Merkmale (Orientierungshilfe)"
            note="Nur ankreuzen, was zutrifft. Nicht angekreuzt = unbekannt; unbekannte Merkmale verbreitern die Spanne."
          >
            {groups.error && <ErrorBox error={groups.error} />}
            {groups.loading && <Loading />}
            {groups.data && (
              <FeatureTabs groups={groups.data} chosen={form.features} onChange={(features) => set("features", features)} />
            )}
            <label className="mt-4 flex items-start gap-2 border-t border-border pt-3 text-sm">
              <input type="checkbox" className="mt-0.5" checked={form.others_absent} onChange={(e) => set("others_absent", e.target.checked)} />
              Alle nicht angekreuzten Merkmale treffen <strong>nicht</strong> zu (engere Spanne)
            </label>
          </Card>
          <button
            type="submit"
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg bg-accent px-5 py-2.5 font-medium text-white hover:opacity-90 disabled:opacity-60"
          >
            {busy && <Loader2 size={16} className="animate-spin" />} Berechnen
          </button>
        </form>

        <div className="lg:sticky lg:top-20 lg:self-start">
          {error && <ErrorBox error={error} />}
          {!result && !error && (
            <Card>
              <p className="flex items-start gap-2 text-sm text-muted">
                <Info size={16} className="mt-0.5 shrink-0" /> Angaben eintragen und „Berechnen“ drücken. Das Ergebnis erscheint hier.
              </p>
            </Card>
          )}
          {result && <ResultCard result={result} form={form} />}
        </div>
      </div>
    </>
  );
}

const INPUT = "w-full rounded-md border border-border bg-bg px-2.5 py-1.5 text-sm outline-none focus:border-accent";

function Field({ label, className, children }: { label: string; className?: string; children: ReactNode }) {
  return (
    <label className={clsx("block", className)}>
      <span className="mb-1 block text-xs font-medium text-muted">{label}</span>
      {children}
    </label>
  );
}

function NumberField({ label, value, onChange, min, max, step = "any" }: {
  label: string; value: number; onChange: (v: number) => void; min: number; max: number; step?: number | "any";
}) {
  return (
    <Field label={label} className="col-span-6 sm:col-span-2">
      <input required type="number" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} className={clsx(INPUT, "tabular")} />
    </Field>
  );
}

function FeatureTabs({ groups, chosen, onChange }: {
  groups: FeatureGroup[]; chosen: Record<string, boolean>; onChange: (f: Record<string, boolean>) => void;
}) {
  const [active, setActive] = useState(groups[0]?.id);
  const group = groups.find((g) => g.id === active) ?? groups[0];
  const count = (g: FeatureGroup) => [...g.minus, ...g.plus].filter((f) => chosen[f.id]).length;
  const toggle = (id: string, on: boolean) => {
    const next = { ...chosen };
    if (on) next[id] = true;
    else delete next[id];
    onChange(next);
  };
  return (
    <>
      <div role="tablist" className="flex flex-wrap gap-1 border-b border-border pb-2">
        {groups.map((g) => (
          <button
            key={g.id}
            type="button"
            role="tab"
            aria-selected={g.id === group.id}
            onClick={() => setActive(g.id)}
            className={clsx(
              "rounded-md px-2.5 py-1 text-sm",
              g.id === group.id ? "bg-ink text-bg" : "text-muted hover:bg-subtle hover:text-ink",
            )}
          >
            {g.name}
            {count(g) > 0 && <span className="ml-1 rounded-full bg-accent px-1.5 text-xs text-white">{count(g)}</span>}
          </button>
        ))}
      </div>
      <div className="mt-3 grid gap-4 md:grid-cols-2">
        {(["minus", "plus"] as const).map((side) => (
          <div key={side}>
            <div className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted">
              {side === "minus" ? "wohnwertmindernd (−)" : "wohnwerterhöhend (+)"}
            </div>
            <ul className="space-y-1.5">
              {group[side].map((f) => (
                <li key={f.id}>
                  <label className="flex items-start gap-2 text-sm">
                    <input type="checkbox" className="mt-0.5" checked={!!chosen[f.id]} onChange={(e) => toggle(f.id, e.target.checked)} />
                    {f.text}
                  </label>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </>
  );
}

const VERDICT = {
  definitely_over: { icon: AlertTriangle, color: STATUS_COLOR.likely_over, title: "Über der Grenze – auch im günstigsten Fall für den Vermieter" },
  possibly_over: { icon: CircleHelp, color: STATUS_COLOR.uncertain, title: "Möglicherweise über der Grenze" },
  definitely_compliant: { icon: Check, color: STATUS_COLOR.likely_compliant, title: "Zulässig – auch im ungünstigsten Fall für den Vermieter" },
  not_assessable: { icon: Info, color: "rgb(var(--muted))", title: "Nicht bewertbar" },
};

function ResultCard({ result, form }: { result: CheckResult; form: CheckRequest }) {
  const v = VERDICT[result.verdict];
  const Icon = v.icon;
  return (
    <Card>
      <div className="flex items-start gap-3 rounded-lg p-3" style={{ background: `${v.color}1f` }}>
        <Icon size={22} style={{ color: v.color }} className="shrink-0" aria-hidden />
        <div>
          <div className="font-semibold">{v.title}</div>
          {result.verdict === "definitely_over" && result.excess_min !== null && (
            <div className="text-sm">
              Mindestens <strong>{eur(result.excess_min)}</strong> pro Monat zu viel (sofern keine Ausnahme wie Vormiete oder
              umfassende Modernisierung gilt).
            </div>
          )}
          {result.verdict === "possibly_over" && (
            <div className="text-sm">
              Wahrscheinlichkeit über der Grenze: <strong>{pct(result.p_over_cap)}</strong>. Mehr Angaben zu den Merkmalen engen die
              Spanne ein.
            </div>
          )}
          {!result.in_scope && <div className="text-sm">{result.reasons_out_of_scope.join("; ")}</div>}
        </div>
      </div>

      {result.exempt_new_build !== false && result.in_scope && (
        <p className="mt-3 rounded-lg bg-unclear/15 p-2.5 text-xs">
          Erstbezug nach dem 1.10.2014: Neubauten sind von der Mietpreisbremse ausgenommen (§ 556f BGB). Werte nur zur Orientierung.
        </p>
      )}

      {result.ovm && result.cap && (
        <>
          <dl className="tabular mt-4 grid grid-cols-2 gap-3 text-sm">
            <Item label="Ortsübliche Vergleichsmiete" value={`${num(result.ovm.low, 2)} – ${num(result.ovm.high, 2)} €/m²`} />
            <Item label="Höchstzulässig / Monat" value={`${eur(result.cap.low * form.area_m2)} – ${eur(result.cap.high * form.area_m2)}`} />
            <Item label="Ihre Miete" value={`${num(result.rent_per_m2, 2)} €/m²`} />
            <Item label="P(über Grenze)" value={pct(result.p_over_cap)} />
          </dl>
          <div className="mt-5">
            <RentScale
              asking={result.rent_per_m2}
              strictLow={result.ovm.low}
              strictHigh={result.ovm.high}
              p10={result.ovm_p10}
              p50={result.ovm_p50}
              p90={result.ovm_p90}
            />
          </div>
        </>
      )}

      <div className="mt-4 space-y-1 border-t border-border pt-3 text-xs text-muted">
        <div>
          Lage: <strong className="text-ink">{result.geo.wohnlagen.join(", ")}</strong> · {result.geo.regions.join("/")} ·{" "}
          {PRECISION[result.geo.precision] ?? result.geo.precision}
          {result.geo.bezirk && ` · ${result.geo.bezirk}`}
        </div>
        {result.cells.map((c) => (
          <div key={`${c.wohnlage}-${c.row}`} className="tabular">
            Mietspiegelfeld {c.wohnlage}, Zeile {c.row} ({c.period}): {num(c.lower, 2)} / {num(c.mean, 2)} / {num(c.upper, 2)} €/m²
          </div>
        ))}
        <div>
          Die Orientierungshilfe zur Spanneneinordnung ist nicht Teil des qualifizierten Mietspiegels. Die Wahrscheinlichkeit
          schätzt unbekannte Merkmale aus ihrer Häufigkeit in Berliner Inseraten.
        </div>
      </div>
    </Card>
  );
}

function Item({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-subtle p-2.5">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  );
}
