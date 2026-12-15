"use client";
import clsx from "clsx";
import { AlertTriangle, ArrowUp, Check, CircleHelp, Info, Loader2, Minus, Plus, RotateCcw } from "lucide-react";
import { type FormEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { RentScale } from "@/components/RentScale";
import { Card, ErrorBox, Loading, Num, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { DEFAULTS, loadDraft, saveDraft } from "@/lib/checkDraft";
import { eur, num, pct } from "@/lib/format";
import type { CheckRequest, CheckResult, FeatureGroup } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const PRECISION: Record<string, string> = {
  address: "exakte Adresse",
  street: "Straße (mehrere Wohnlagen möglich)",
  plz: "nur PLZ",
  none: "nicht gefunden – alle Wohnlagen möglich",
};

/** The result follows the form: every valid change is sent after a short pause, and only the
 * newest answer is shown. */
function useLiveCheck(form: CheckRequest, valid: () => boolean) {
  const [result, setResult] = useState<{ check: CheckResult; form: CheckRequest } | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [busy, setBusy] = useState(false);
  const newest = useRef(0);
  useEffect(() => {
    const id = ++newest.current;
    if (!valid()) {
      setBusy(false);
      return;
    }
    setBusy(true);
    const timer = setTimeout(async () => {
      try {
        const check = await api.check(form);
        if (id !== newest.current) return;
        setResult({ check, form });
        setError(null);
      } catch (err) {
        if (id === newest.current) setError(err as Error);
      } finally {
        if (id === newest.current) setBusy(false);
      }
    }, 350);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [form]);
  return { result, error, busy };
}

export default function RentCheckPage() {
  const groups = useApi(api.features, []);
  const [form, setForm] = useState<CheckRequest>(DEFAULTS);
  const element = useRef<HTMLFormElement>(null);
  useEffect(() => {
    const draft = loadDraft();
    if (draft) setForm(draft);
  }, []);
  // Keeps the entries when the page is left or reloaded.
  useEffect(() => {
    if (form !== DEFAULTS) saveDraft(form);
  }, [form]);
  const isValid = () => element.current?.checkValidity() ?? true;
  const { result, error, busy } = useLiveCheck(form, isValid);
  const example = form === DEFAULTS;
  const set = <K extends keyof CheckRequest>(key: K, value: CheckRequest[K]) => setForm((f) => ({ ...f, [key]: value }));
  const submit = (e: FormEvent) => {
    e.preventDefault();
    document.getElementById("ergebnis")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <>
      <PageHeader
        title="Ist meine Miete zu hoch?"
        lead="Adresse, Baujahr und Miete eintragen. Das Ergebnis rechnet bei jeder Änderung mit, nach Berliner Mietspiegel 2026 und Mietpreisbremse (§ 556d BGB)."
      />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,29rem)]">
        <form ref={element} onSubmit={submit} className="order-2 space-y-5 lg:order-1">
          <Card title="Wohnung" note={example ? "Zum Ausprobieren ist ein Beispiel eingetragen. Einfach überschreiben." : undefined}>
            <div className="grid grid-cols-6 gap-x-3 gap-y-4">
              <Field label="Straße" className="col-span-6 sm:col-span-3">
                <input required autoComplete="address-line1" value={form.street} onChange={(e) => set("street", e.target.value)} className="input" />
              </Field>
              <Field label="Hausnummer" className="col-span-3 sm:col-span-1">
                <input value={form.number} onChange={(e) => set("number", e.target.value)} className="input" />
              </Field>
              <Field label="PLZ" className="col-span-3 sm:col-span-2">
                <input inputMode="numeric" pattern="1[0-4][0-9]{3}" title="Berliner Postleitzahl" value={form.plz} onChange={(e) => set("plz", e.target.value)} className="input invalid:border-over" />
              </Field>
              <NumberField label="Wohnfläche (m²)" value={form.area_m2} min={10} max={500} onChange={(v) => set("area_m2", v)} />
              <NumberField label="Baujahr" value={form.year_built} min={1800} max={2030} step={1} onChange={(v) => set("year_built", v)} />
              <Field label="Energie kWh/(m²·a), optional" className="col-span-6 sm:col-span-2">
                <input
                  type="number"
                  min={0}
                  max={1000}
                  step="any"
                  value={form.energy_kwh ?? ""}
                  onChange={(e) => set("energy_kwh", e.target.value ? Number(e.target.value) : null)}
                  className="input tabular invalid:border-over"
                />
              </Field>
              <div className="col-span-6 rounded-xl bg-surface p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <label htmlFor="rent" className="font-semibold">Nettokaltmiete pro Monat</label>
                  <span className="flex items-center gap-2 text-2xl font-semibold tracking-tight">
                    <RentInput value={form.rent_cold} onChange={(v) => set("rent_cold", v)} /> €
                  </span>
                </div>
                <input
                  type="range"
                  aria-label="Nettokaltmiete einstellen"
                  min={200}
                  max={Math.max(3000, form.rent_cold)}
                  step={10}
                  value={form.rent_cold}
                  onChange={(e) => set("rent_cold", Number(e.target.value))}
                  className="mt-3 h-6 w-full cursor-pointer accent-ink"
                />
              </div>
              <Toggle className="col-span-6" checked={form.full_equipment} onChange={(v) => set("full_equipment", v)}>
                Sammelheizung, Bad und WC in der Wohnung
              </Toggle>
            </div>
          </Card>

          <Card
            title="Was trifft auf die Wohnung zu?"
            note="Merkmale der Orientierungshilfe. Was offen bleibt, gilt als unbekannt und macht die Spanne breiter."
          >
            {groups.error && <ErrorBox error={groups.error} />}
            {groups.loading && <Loading />}
            {groups.data && (
              <FeatureTabs groups={groups.data} chosen={form.features} onChange={(features) => set("features", features)} />
            )}
            <div className="mt-6">
              <Toggle checked={form.others_absent} onChange={(v) => set("others_absent", v)}>
                Alle nicht gewählten Merkmale treffen <strong>nicht</strong> zu (engere Spanne)
              </Toggle>
            </div>
          </Card>
          {!example && (
            <button type="button" onClick={() => { saveDraft(null); setForm(DEFAULTS); }} className="inline-flex h-11 items-center gap-2 rounded-lg px-4 font-medium hover:bg-surface">
              <RotateCcw size={17} /> Zurück zum Beispiel
            </button>
          )}
        </form>

        <div id="ergebnis" className="order-1 lg:sticky lg:top-20 lg:order-2 lg:self-start">
          {error && <ErrorBox error={error} />}
          {!result && !error && <Loading label="Berechne …" />}
          {result && !error && <ResultCard result={result.check} form={result.form} busy={busy} />}
        </div>
        {result && !error && <ResultBar result={result.check} />}
      </div>
    </>
  );
}

/** Text field that may be empty or half typed without sending a wrong rent. */
function RentInput({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  return <DraftNumber id="rent" value={value} min={1} max={20000} onChange={onChange} className="input tabular !w-32 text-right !text-2xl font-semibold tracking-tight invalid:border-over" />;
}

function DraftNumber({ value, onChange, min, max, step = "any", className, id }: {
  value: number; onChange: (v: number) => void; min: number; max: number; step?: number | "any"; className: string; id?: string;
}) {
  const [draft, setDraft] = useState(String(value));
  useEffect(() => setDraft((d) => (d !== "" && Number(d) === value ? d : String(value))), [value]);
  return (
    <input
      id={id}
      required
      type="number"
      inputMode="decimal"
      min={min}
      max={max}
      step={step}
      value={draft}
      onChange={(e) => {
        setDraft(e.target.value);
        if (e.target.value !== "" && e.target.validity.valid) onChange(Number(e.target.value));
      }}
      onBlur={() => setDraft(String(value))}
      className={className}
    />
  );
}

function Toggle({ checked, onChange, className, children }: {
  checked: boolean; onChange: (v: boolean) => void; className?: string; children: ReactNode;
}) {
  return (
    <label className={clsx("flex cursor-pointer items-center gap-3 text-[15px]", className)}>
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="peer sr-only" />
      <span
        aria-hidden
        className={clsx(
          "relative h-7 w-12 shrink-0 rounded-full transition-colors peer-focus-visible:outline peer-focus-visible:outline-[3px] peer-focus-visible:outline-offset-2 peer-focus-visible:outline-ink",
          checked ? "bg-ink" : "bg-border",
        )}
      >
        <span className={clsx("absolute left-1 top-1 h-5 w-5 rounded-full bg-bg transition-transform", checked && "translate-x-5")} />
      </span>
      <span>{children}</span>
    </label>
  );
}

function Field({ label, className, children }: { label: string; className?: string; children: ReactNode }) {
  return (
    <label className={clsx("block", className)}>
      <span className="mb-1.5 block truncate text-sm font-medium">{label}</span>
      {children}
    </label>
  );
}

function NumberField({ label, ...input }: {
  label: string; value: number; onChange: (v: number) => void; min: number; max: number; step?: number | "any";
}) {
  return (
    <Field label={label} className="col-span-3 sm:col-span-2">
      <DraftNumber {...input} className="input tabular invalid:border-over" />
    </Field>
  );
}

const SIDES = {
  plus: { title: "Wohnwerterhöhend", icon: Plus, on: "bg-ink text-bg" },
  minus: { title: "Wohnwertmindernd", icon: Minus, on: "bg-ink text-bg" },
} as const;

function FeatureTabs({ groups, chosen, onChange }: {
  groups: FeatureGroup[]; chosen: Record<string, boolean>; onChange: (f: Record<string, boolean>) => void;
}) {
  const [active, setActive] = useState(groups[0]?.id);
  const group = groups.find((g) => g.id === active) ?? groups[0];
  const count = (g: FeatureGroup) => [...g.minus, ...g.plus].filter((f) => chosen[f.id]).length;
  const toggle = (id: string) => {
    const next = { ...chosen };
    if (next[id]) delete next[id];
    else next[id] = true;
    onChange(next);
  };
  return (
    <>
      <div role="tablist" aria-label="Merkmalgruppe" className="flex flex-wrap gap-1.5">
        {groups.map((g) => (
          <button
            key={g.id}
            type="button"
            role="tab"
            aria-selected={g.id === group.id}
            onClick={() => setActive(g.id)}
            className={clsx(
              "h-10 rounded-lg px-3.5 text-[15px] font-medium transition-colors",
              g.id === group.id ? "bg-ink text-bg" : "bg-surface hover:bg-subtle",
            )}
          >
            {g.name}
            {count(g) > 0 && <span className="tabular ml-2 rounded-full bg-over px-2 py-0.5 text-[13px] text-white">{count(g)}</span>}
          </button>
        ))}
      </div>
      <div className="mt-6 grid gap-x-5 gap-y-7 md:grid-cols-2">
        {(["plus", "minus"] as const).map((side) => {
          const { title, icon: Icon, on } = SIDES[side];
          return (
            <div key={side}>
              <div className="mb-2.5 flex items-center gap-2 font-semibold">
                <Icon size={18} strokeWidth={2.5} aria-hidden /> {title}
              </div>
              <ul className="space-y-1.5">
                {group[side].map((f) => (
                  <li key={f.id}>
                    <button
                      type="button"
                      aria-pressed={!!chosen[f.id]}
                      onClick={() => toggle(f.id)}
                      className={clsx(
                        "flex min-h-11 w-full items-center gap-3 rounded-xl px-3.5 py-2 text-left text-sm leading-snug transition-colors",
                        chosen[f.id] ? `${on} font-medium` : "bg-surface hover:bg-subtle",
                      )}
                    >
                      <span
                        aria-hidden
                        className={clsx(
                          "grid h-5 w-5 shrink-0 place-items-center rounded-md",
                          chosen[f.id] ? "bg-bg text-ink" : "ring-2 ring-inset ring-border",
                        )}
                      >
                        {chosen[f.id] && <Check size={14} strokeWidth={3} />}
                      </span>
                      {f.text}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>
    </>
  );
}

const VERDICT = {
  definitely_over: { icon: AlertTriangle, field: "bg-[#b92e27] text-white", title: "Über der Grenze, auch im günstigsten Fall für den Vermieter" },
  possibly_over: { icon: CircleHelp, field: "bg-subtle text-ink", title: "Möglicherweise über der Grenze" },
  definitely_compliant: { icon: Check, field: "bg-ink text-bg", title: "Zulässig, auch im ungünstigsten Fall für den Vermieter" },
  not_assessable: { icon: Info, field: "bg-subtle text-ink", title: "Nicht bewertbar" },
};

function ResultCard({ result, form, busy }: { result: CheckResult; form: CheckRequest; busy: boolean }) {
  const v = VERDICT[result.verdict];
  const Icon = v.icon;
  return (
    <section aria-label="Ergebnis" className="overflow-hidden rounded-2xl border border-border">
      <div className={clsx("p-6 transition-colors duration-500 sm:p-7", v.field)}>
        <div className="flex items-start gap-2.5 font-semibold" aria-live="polite">
          <Icon size={22} className="mt-px shrink-0" aria-hidden />
          <span className="flex-1">{v.title}</span>
          {busy && <Loader2 size={18} className="mt-0.5 animate-spin" aria-label="rechnet" />}
        </div>
        {result.verdict === "definitely_over" && result.excess_min !== null && (
          <>
            <div className="mt-4 text-6xl font-semibold tracking-tight leading-none sm:text-7xl">
              <Num value={Math.round(result.excess_min)} suffix=" €" />
            </div>
            <p className="mt-2 text-base">
              mindestens pro Monat zu viel, sofern keine Ausnahme wie Vormiete oder umfassende Modernisierung gilt.
            </p>
          </>
        )}
        {(result.verdict === "possibly_over" || result.verdict === "definitely_compliant") && result.p_over_cap !== null && (
          <>
            <div className="mt-4 text-6xl font-semibold tracking-tight leading-none sm:text-7xl">
              <Num value={Math.round(result.p_over_cap * 100)} suffix=" %" />
            </div>
            <p className="mt-2 text-base">
              Wahrscheinlichkeit, dass die Miete über der Grenze liegt.
              {result.verdict === "possibly_over" && " Mehr Angaben zu den Merkmalen engen das Ergebnis ein."}
            </p>
          </>
        )}
        {!result.in_scope && <p className="mt-3">{result.reasons_out_of_scope.join("; ")}</p>}
      </div>

      <div className="p-6 sm:p-7">
        {result.exempt_new_build !== false && result.in_scope && (
          <p className="mb-5 rounded-2xl bg-subtle p-4 text-sm">
            Bei erstmaliger Nutzung nach dem 1.10.2014 ist die Wohnung von der Mietpreisbremse ausgenommen (§ 556f BGB).
            Die Werte dienen dann nur zur Orientierung.
          </p>
        )}

        {result.ovm && result.cap && (
          <>
            <dl className="tabular space-y-2.5 text-[15px]">
              <Item label="Ihre Miete" value={eur(form.rent_cold)} sub={`${num(result.rent_per_m2, 2)} €/m²`} strong />
              <Item label="Höchstens zulässig" value={`${eur(result.cap.low * form.area_m2)} bis ${eur(result.cap.high * form.area_m2)}`} strong />
              <Item label="Ortsübliche Vergleichsmiete" value={`${num(result.ovm.low, 2)} bis ${num(result.ovm.high, 2)} €/m²`} />
              <Item label="Wahrscheinlichkeit über der Grenze" value={pct(result.p_over_cap)} />
            </dl>
            <div className="mt-8">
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

        <details className="mt-6 text-sm">
          <summary className="cursor-pointer py-2 font-semibold">So kommt das Ergebnis zustande</summary>
          <div className="mt-1 space-y-2 text-muted">
            <p>
              Wohnlage <strong className="text-ink">{result.geo.wohnlagen.join(", ")}</strong>, {result.geo.regions.join("/")}
              {result.geo.bezirk && `, ${result.geo.bezirk}`}. Adresse: {PRECISION[result.geo.precision] ?? result.geo.precision}.
            </p>
            {result.cells.map((c) => (
              <p key={`${c.wohnlage}-${c.row}`} className="tabular">
                Mietspiegelfeld {c.wohnlage}, Zeile {c.row} ({c.period}): {num(c.lower, 2)} / {num(c.mean, 2)} / {num(c.upper, 2)} €/m²
              </p>
            ))}
            <p>
              Die Orientierungshilfe ist nicht Teil des qualifizierten Mietspiegels. Die Wahrscheinlichkeit schätzt unbekannte
              Merkmale aus ihrer Häufigkeit in Berliner Inseraten.
            </p>
          </div>
        </details>
        <p className="mt-3 text-sm text-muted">Keine Rechtsberatung. Im Zweifel hilft eine Mieterberatung.</p>
      </div>
    </section>
  );
}

/** Small screens: the verdict stays in view above the tab bar while the form is filled in. */
function ResultBar({ result }: { result: CheckResult }) {
  const [hidden, setHidden] = useState(true);
  useEffect(() => {
    const target = document.getElementById("ergebnis");
    if (!target) return;
    const observer = new IntersectionObserver(([entry]) => setHidden(entry.isIntersecting), { rootMargin: "-80px 0px -140px" });
    observer.observe(target);
    return () => observer.disconnect();
  }, []);
  const v = VERDICT[result.verdict];
  const Icon = v.icon;
  const value =
    result.verdict === "definitely_over" && result.excess_min !== null
      ? `mind. ${eur(result.excess_min)} zu viel`
      : result.p_over_cap !== null && result.verdict !== "not_assessable"
        ? `${pct(result.p_over_cap)} über der Grenze`
        : v.title;
  return (
    <a
      href="#ergebnis"
      className={clsx(
        "fixed inset-x-3 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-20 flex h-12 items-center justify-between gap-3 rounded-xl px-5 font-semibold shadow-lg transition-colors lg:hidden",
        hidden && "invisible",
        v.field,
      )}
    >
      <span className="flex items-center gap-2"><Icon size={18} aria-hidden /> {value}</span>
      <ArrowUp size={18} aria-label="zum Ergebnis" />
    </a>
  );
}

function Item({ label, value, sub, strong }: { label: string; value: string; sub?: string; strong?: boolean }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 border-b border-border pb-2.5">
      <dt className="text-muted">{label}</dt>
      <dd className={strong ? "text-xl font-semibold tracking-tight" : "font-semibold"}>
        {value} {sub && <span className="font-sans text-sm font-normal text-muted">({sub})</span>}
      </dd>
    </div>
  );
}
