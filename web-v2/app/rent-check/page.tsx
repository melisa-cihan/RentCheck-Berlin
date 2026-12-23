"use client";
import clsx from "clsx";
import { AlertTriangle, ArrowUp, Check, CircleHelp, Info, Loader2, Minus, Plus, RotateCcw } from "lucide-react";
import { type FormEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { RentScale } from "@/components/RentScale";
import { Card, ErrorBox, Loading, Num, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { DEFAULTS, loadDraft, saveDraft } from "@/lib/checkDraft";
import { eur, eurM2, num, pct } from "@/lib/format";
import type { CheckRequest, CheckResult, FeatureGroup } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const PRECISION: Record<string, string> = {
  address: "exact address",
  street: "street (several location classes possible)",
  plz: "postcode only",
  none: "not found, all location classes possible",
};

const WOHNLAGE: Record<string, string> = { einfach: "simple", mittel: "medium", gut: "good" };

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
    document.getElementById("result")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <>
      <PageHeader
        title="Is my rent too high?"
        lead="Enter address, year built and rent. The result updates with every change, based on the Berlin rent index (Mietspiegel 2026) and the rent brake (Mietpreisbremse, § 556d BGB)."
      />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,29rem)]">
        <form ref={element} onSubmit={submit} className="order-2 space-y-5 lg:order-1">
          <Card title="Your flat" note={example ? "An example is filled in for you to try. Just overwrite it." : undefined}>
            <div className="grid grid-cols-6 gap-x-3 gap-y-4">
              <Field label="Street" className="col-span-6 sm:col-span-3">
                <input required autoComplete="address-line1" value={form.street} onChange={(e) => set("street", e.target.value)} className="input" />
              </Field>
              <Field label="House no." className="col-span-3 sm:col-span-1">
                <input value={form.number} onChange={(e) => set("number", e.target.value)} className="input" />
              </Field>
              <Field label="Postcode" className="col-span-3 sm:col-span-2">
                <input inputMode="numeric" pattern="1[0-4][0-9]{3}" title="Berlin postcode" value={form.plz} onChange={(e) => set("plz", e.target.value)} className="input invalid:border-over" />
              </Field>
              <NumberField label="Floor area (m²)" value={form.area_m2} min={10} max={500} onChange={(v) => set("area_m2", v)} />
              <NumberField label="Year built" value={form.year_built} min={1800} max={2030} step={1} onChange={(v) => set("year_built", v)} />
              <Field label="Energy kWh/(m²·a), optional" className="col-span-6 sm:col-span-2">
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
              <div className="col-span-6 rounded-3xl bg-bg p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <label htmlFor="rent" className="font-semibold">Net cold rent per month</label>
                  <span className="flex items-center gap-2 text-2xl font-semibold tracking-tight">
                    € <RentInput value={form.rent_cold} onChange={(v) => set("rent_cold", v)} />
                  </span>
                </div>
                <input
                  type="range"
                  aria-label="Set net cold rent"
                  min={200}
                  max={Math.max(3000, form.rent_cold)}
                  step={10}
                  value={form.rent_cold}
                  onChange={(e) => set("rent_cold", Number(e.target.value))}
                  className="mt-3 h-6 w-full cursor-pointer accent-ink"
                />
              </div>
              <Toggle className="col-span-6" checked={form.full_equipment} onChange={(v) => set("full_equipment", v)}>
                Central heating, bathroom and WC inside the flat
              </Toggle>
            </div>
          </Card>

          <Card
            title="What applies to the flat?"
            note="Features from the official guidance (Orientierungshilfe). Anything left open counts as unknown and widens the range."
          >
            {groups.error && <ErrorBox error={groups.error} />}
            {groups.loading && <Loading />}
            {groups.data && (
              <FeatureTabs groups={groups.data} chosen={form.features} onChange={(features) => set("features", features)} />
            )}
            <div className="mt-6">
              <Toggle checked={form.others_absent} onChange={(v) => set("others_absent", v)}>
                All features not selected do <strong>not</strong> apply (narrower range)
              </Toggle>
            </div>
          </Card>
          {!example && (
            <button type="button" onClick={() => { saveDraft(null); setForm(DEFAULTS); }} className="inline-flex h-11 items-center gap-2 rounded-full px-4 font-medium hover:bg-surface">
              <RotateCcw size={17} /> Back to the example
            </button>
          )}
        </form>

        <div id="result" className="order-1 lg:sticky lg:top-20 lg:order-2 lg:self-start">
          {error && <ErrorBox error={error} />}
          {!result && !error && <Loading label="Calculating …" />}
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
  plus: { title: "Raises the value", icon: Plus, on: "bg-ink text-bg" },
  minus: { title: "Lowers the value", icon: Minus, on: "bg-ink text-bg" },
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
      <div role="tablist" aria-label="Feature group" className="flex flex-wrap gap-1.5">
        {groups.map((g) => (
          <button
            key={g.id}
            type="button"
            role="tab"
            aria-selected={g.id === group.id}
            onClick={() => setActive(g.id)}
            className={clsx(
              "h-10 rounded-full px-4 text-[15px] font-medium transition-colors",
              g.id === group.id ? "bg-ink text-bg" : "bg-bg hover:bg-subtle",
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
                        "flex min-h-11 w-full items-center gap-3 rounded-2xl px-3.5 py-2 text-left text-sm leading-snug transition-colors",
                        chosen[f.id] ? `${on} font-medium` : "bg-bg hover:bg-subtle",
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
  definitely_over: { icon: AlertTriangle, field: "bg-[radial-gradient(circle_at_15%_0%,#d84a3d_20%,#a82522_65%,#5c1216_120%)] text-white", title: "Over the limit, even in the best case for the landlord" },
  possibly_over: { icon: CircleHelp, field: "bg-subtle text-ink", title: "Possibly over the limit" },
  definitely_compliant: { icon: Check, field: "bg-ink text-bg", title: "Compliant, even in the worst case for the landlord" },
  exempt_new_build: { icon: Info, field: "bg-subtle text-ink", title: "The rent brake does not apply (new building)" },
  possibly_exempt: { icon: CircleHelp, field: "bg-subtle text-ink", title: "Depends on when the flat was first used" },
  not_assessable: { icon: Info, field: "bg-subtle text-ink", title: "Not assessable" },
};

function ResultCard({ result, form, busy }: { result: CheckResult; form: CheckRequest; busy: boolean }) {
  const v = VERDICT[result.verdict];
  const Icon = v.icon;
  const exempt = result.verdict === "exempt_new_build";
  return (
    <section aria-label="Result" className="overflow-hidden rounded-[1.75rem] bg-surface">
      <div className={clsx("p-6 transition-colors duration-500 sm:p-7", v.field)}>
        <div className="flex items-start gap-2.5 font-semibold" aria-live="polite">
          <Icon size={22} className="mt-px shrink-0" aria-hidden />
          <span className="flex-1">{v.title}</span>
          {busy && <Loader2 size={18} className="mt-0.5 animate-spin" aria-label="calculating" />}
        </div>
        {result.verdict === "definitely_over" && result.excess_min !== null && (
          <>
            <div className="mt-4 text-6xl font-semibold tracking-tight leading-none sm:text-7xl">
              <Num value={Math.round(result.excess_min)} prefix="€" />
            </div>
            <p className="mt-2 text-base">
              is the least you pay above the limit each month, unless an exemption such as a higher previous rent or comprehensive modernisation applies.
            </p>
          </>
        )}
        {(result.verdict === "possibly_over" || result.verdict === "definitely_compliant") && result.p_over_cap !== null && (
          <>
            <div className="mt-4 text-6xl font-semibold tracking-tight leading-none sm:text-7xl">
              <Num value={Math.round(result.p_over_cap * 100)} suffix="%" />
            </div>
            <p className="mt-2 text-base">
              Probability that the rent is over the limit.
              {result.verdict === "possibly_over" && " More details about the features narrow the result down."}
            </p>
          </>
        )}
        {exempt && (
          <p className="mt-3 text-base">
            Flats first used and rented out after 1 October 2014 are exempt (§&nbsp;556f&nbsp;BGB), so the 10% limit does not
            apply, even for a contract signed today.
            {result.ovm && " The comparative rent below is for orientation only."}
          </p>
        )}
        {result.verdict === "possibly_exempt" && (
          <p className="mt-3 text-base">
            First used after 1 October 2014: exempt from the rent brake (§&nbsp;556f&nbsp;BGB). First used before: the limit
            below applies.
          </p>
        )}
        {!result.in_scope && !exempt && <p className="mt-3">{result.reasons_out_of_scope.join("; ")}</p>}
      </div>

      <div className="p-6 sm:p-7">
        {result.ovm && result.cap && (
          <>
            <dl className="tabular space-y-2.5 text-[15px]">
              <Item label="Your rent" value={eur(form.rent_cold)} sub={eurM2(result.rent_per_m2)} strong />
              {!exempt && <Item label="Maximum permitted" value={`${eur(result.cap.low * form.area_m2)} to ${eur(result.cap.high * form.area_m2)}`} strong />}
              <Item label="Local comparative rent" value={`€${num(result.ovm.low, 2)} to ${eurM2(result.ovm.high)}`} />
              {!exempt && <Item label="Probability over the limit" value={pct(result.p_over_cap)} />}
            </dl>
            <div className="mt-8">
              <RentScale
                limitApplies={!exempt}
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
          <summary className="cursor-pointer py-2 font-semibold">How this result is calculated</summary>
          <div className="mt-1 space-y-2 text-muted">
            <p>
              Location class <strong className="text-ink">{result.geo.wohnlagen.map((w) => WOHNLAGE[w] ?? w).join(", ")}</strong>,{" "}
              {result.geo.regions.map((r) => (r === "Ost" ? "East" : r)).join("/")} Berlin
              {result.geo.bezirk && `, ${result.geo.bezirk}`}. Address: {PRECISION[result.geo.precision] ?? result.geo.precision}.
            </p>
            {result.cells.map((c) => (
              <p key={`${c.wohnlage}-${c.row}`} className="tabular">
                Mietspiegel cell: {WOHNLAGE[c.wohnlage] ?? c.wohnlage} location, row {c.row} ({c.period.replace(/^bis/, "up to").replace("bis", "to")}): {num(c.lower, 2)} / {num(c.mean, 2)} / {num(c.upper, 2)} €/m²
              </p>
            ))}
            <p>
              The Orientierungshilfe is not part of the qualified Mietspiegel. The probability estimates unknown features from
              how often they appear in Berlin listings.
            </p>
          </div>
        </details>
        <p className="mt-3 text-sm text-muted">Not legal advice. If in doubt, ask a tenants’ advice service.</p>
      </div>
    </section>
  );
}

/** Small screens: the verdict stays in view above the tab bar while the form is filled in. */
function ResultBar({ result }: { result: CheckResult }) {
  const [hidden, setHidden] = useState(true);
  useEffect(() => {
    const target = document.getElementById("result");
    if (!target) return;
    const observer = new IntersectionObserver(([entry]) => setHidden(entry.isIntersecting), { rootMargin: "-80px 0px -140px" });
    observer.observe(target);
    return () => observer.disconnect();
  }, []);
  const v = VERDICT[result.verdict];
  const Icon = v.icon;
  const value =
    result.verdict === "definitely_over" && result.excess_min !== null
      ? `at least ${eur(result.excess_min)} too much`
      : result.p_over_cap !== null && (result.verdict === "possibly_over" || result.verdict === "definitely_compliant")
        ? `${pct(result.p_over_cap)} over the limit`
        : v.title;
  return (
    <a
      href="#result"
      className={clsx(
        "fixed inset-x-3 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-20 flex h-12 items-center justify-between gap-3 rounded-xl px-5 font-semibold shadow-lg transition-colors lg:hidden",
        hidden && "invisible",
        v.field,
      )}
    >
      <span className="flex items-center gap-2"><Icon size={18} aria-hidden /> {value}</span>
      <ArrowUp size={18} aria-label="to the result" />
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
