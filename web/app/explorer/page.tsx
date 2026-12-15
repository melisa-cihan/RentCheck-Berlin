"use client";
// Explorer: filter, sort and inspect every assessed flat. The filter state lives in the URL, so a
// view can be bookmarked or shared.
import clsx from "clsx";
import { ChevronLeft, ChevronRight, Download, LayoutGrid, Search, Table2 } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { ListingCards } from "@/components/explorer/ListingCards";
import { ListingDetail } from "@/components/explorer/ListingDetail";
import { ListingTable } from "@/components/explorer/ListingTable";
import { Chips, ErrorBox, Loading, PageHeader, Segmented } from "@/components/ui";
import { api, queryString, type Params } from "@/lib/api";
import { num } from "@/lib/format";
import { STATUS_COLOR, STATUS_ORDER } from "@/lib/palette";
import type { Meta, Row } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const LIST_KEYS = ["portal", "category", "status", "bezirk"] as const;
const RANGE_KEYS = ["area_min", "area_max", "rooms_min", "rooms_max"] as const;
const ALL = "Alle Spalten";
const PAGE_SIZES = [25, 50, 100];

export default function ExplorerPage() {
  return (
    <Suspense fallback={<Loading />}>
      <Explorer />
    </Suspense>
  );
}

function Explorer() {
  const meta = useApi(api.meta, []);
  if (meta.error) return <ErrorBox error={meta.error} />;
  if (!meta.data) return <Loading />;
  return <ExplorerView meta={meta.data} />;
}

function useUrlState() {
  const params = useSearchParams();
  const router = useRouter();
  const path = usePathname();
  const get = (key: string, fallback = "") => params.get(key) ?? fallback;
  const getAll = (key: string) => params.getAll(key);
  const set = useCallback(
    (changes: Params, resetPage = true) => {
      const next: Params = {};
      params.forEach((_, key) => {
        next[key] = params.getAll(key);
      });
      Object.assign(next, changes);
      if (resetPage && !("page" in changes)) delete next.page;
      router.replace(`${path}${queryString(next)}`, { scroll: false });
    },
    [params, path, router],
  );
  return { params, get, getAll, set };
}

function ExplorerView({ meta }: { meta: Meta }) {
  const url = useUrlState();
  const view = url.get("view", "table") as "table" | "cards";
  const group = url.get("group", Object.keys(meta.groups)[0]);
  const sort = url.get("sort", "p_over_cap");
  const order = url.get("order", "desc") as "asc" | "desc";
  const page = Number(url.get("page", "1"));
  const size = Number(url.get("size", "50"));
  const [open, setOpen] = useState<Row | null>(null);

  const query: Params = useMemo(() => {
    const q: Params = { sort, order, page, size };
    for (const key of LIST_KEYS) q[key] = url.getAll(key);
    for (const key of RANGE_KEYS) q[key] = url.get(key) || undefined;
    q.q = url.get("q") || undefined;
    return q;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [url.params.toString()]);
  const result = useApi(() => api.listings(query), [JSON.stringify(query)]);

  const columns = useMemo(
    () => [...meta.pinned, ...(group === ALL ? Object.values(meta.groups).flat() : meta.groups[group] ?? [])],
    [meta, group],
  );
  const onSort = (key: string) =>
    url.set({ sort: key, order: sort === key && order === "desc" ? "asc" : "desc" });
  const total = result.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / size));
  const { page: _page, size: _size, sort: _sort, order: _order, ...filters } = query;

  return (
    <>
      <PageHeader
        title="Jede Wohnung einzeln nachsehen"
        lead="Alle bewerteten Wohnungen, jede nur einmal. Anklicken zeigt, wie die Einordnung zustande kommt."
      >
        <a
          href={`/api/listings.csv${queryString({ ...filters, sort, order })}`}
          className="inline-flex h-12 items-center gap-2 rounded-lg border border-border px-5 font-medium hover:border-ink"
        >
          <Download size={18} /> Als CSV laden
        </a>
      </PageHeader>

      <Filters meta={meta} url={url} />

      <div className="mb-4 mt-10 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <h2 className="tabular text-3xl font-semibold tracking-tight">{num(total)} Wohnungen</h2>
        </div>
        <Segmented
          label="Ansicht"
          value={view}
          onChange={(v) => url.set({ view: v }, false)}
          options={[
            { key: "table", label: <><Table2 size={14} /> Tabelle</> },
            { key: "cards", label: <><LayoutGrid size={14} /> Karten</> },
          ]}
        />
      </div>

      {result.data && total > 0 && (
        <div className="mb-6">
          <div className="flex h-2.5 gap-0.5 overflow-hidden rounded-full" aria-hidden>
            {STATUS_ORDER.map((s) => (
              <div
                key={s}
                className="transition-[flex-grow] duration-500"
                style={{ flexGrow: result.data!.status_counts[s], flexBasis: 0, background: STATUS_COLOR[s] }}
              />
            ))}
          </div>
          <div className="mt-2.5 flex flex-wrap gap-x-6 gap-y-1 text-[15px]">
            {STATUS_ORDER.map((s) => (
              <span key={s} className="tabular inline-flex items-center gap-2">
                <span className="h-3 w-3 rounded" style={{ background: STATUS_COLOR[s] }} aria-hidden />
                <strong>{num(result.data!.status_counts[s])}</strong> {meta.value_labels.prob_class[s]}
              </span>
            ))}
          </div>
        </div>
      )}

      {view === "table" && (
        <div className="mb-3 flex flex-wrap items-center gap-1.5" role="tablist" aria-label="Spaltengruppe">
          <span className="mr-1 text-[15px] font-medium">Spalten</span>
          {[...Object.keys(meta.groups), ALL].map((g) => (
            <button
              key={g}
              type="button"
              role="tab"
              aria-selected={group === g}
              onClick={() => url.set({ group: g }, false)}
              className={clsx(
                "min-h-9 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors",
                group === g ? "bg-ink text-bg" : "text-muted hover:bg-subtle hover:text-ink",
              )}
            >
              {g}
            </button>
          ))}
        </div>
      )}

      {result.error && <ErrorBox error={result.error} />}
      {result.loading && !result.data && <Loading />}
      {result.data && (
        <div className={clsx("transition-opacity", result.loading && "opacity-50")}>
          {result.data.rows.length === 0 ? (
            <p className="rounded-2xl bg-surface p-12 text-center text-base text-muted">
              Keine Wohnungen für diese Filter.
            </p>
          ) : view === "table" ? (
            <ListingTable rows={result.data.rows} columns={columns} meta={meta} sort={sort} order={order} onSort={onSort} onOpen={setOpen} />
          ) : (
            <ListingCards rows={result.data.rows} meta={meta} onOpen={setOpen} />
          )}
        </div>
      )}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm">
        <label className="flex items-center gap-2 text-muted">
          pro Seite
          <select
            value={size}
            onChange={(e) => url.set({ size: e.target.value })}
            className="h-11 rounded-xl border border-border bg-bg px-3 text-ink"
          >
            {PAGE_SIZES.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => url.set({ page: page - 1 }, false)}
            className="grid h-11 w-11 place-items-center rounded-full bg-surface hover:bg-subtle disabled:opacity-40"
            aria-label="vorige Seite"
          >
            <ChevronLeft size={16} />
          </button>
          <span className="tabular">Seite {page} von {pages}</span>
          <button
            type="button"
            disabled={page >= pages}
            onClick={() => url.set({ page: page + 1 }, false)}
            className="grid h-11 w-11 place-items-center rounded-full bg-surface hover:bg-subtle disabled:opacity-40"
            aria-label="nächste Seite"
          >
            <ChevronRight size={16} />
          </button>
        </div>
      </div>

      <ListingDetail row={open} meta={meta} onClose={() => setOpen(null)} />
    </>
  );
}

function Filters({ meta, url }: { meta: Meta; url: ReturnType<typeof useUrlState> }) {
  const [text, setText] = useState(url.get("q"));
  useEffect(() => {
    const id = setTimeout(() => text !== url.get("q") && url.set({ q: text }), 300);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text]);
  const active = [...LIST_KEYS, ...RANGE_KEYS, "q"].some((k) => url.params.has(k));
  return (
    <div className="space-y-6 rounded-2xl border border-border p-5 sm:p-7">
      <div className="flex flex-wrap items-center gap-3">
        <label className="relative min-w-[min(100%,16rem)] flex-1">
          <Search size={18} className="absolute left-3.5 top-3.5 text-muted" aria-hidden />
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Straße, PLZ, Ortsteil oder Titel"
            aria-label="Suche"
            className="input !pl-10"
          />
        </label>
        <Range label="Fläche m²" min="area_min" max="area_max" url={url} />
        <Range label="Zimmer" min="rooms_min" max="rooms_max" url={url} step={0.5} />
        {active && (
          <button
            type="button"
            onClick={() => {
              setText("");
              url.set(Object.fromEntries([...LIST_KEYS, ...RANGE_KEYS, "q"].map((k) => [k, undefined])));
            }}
            className="h-11 px-2 text-[15px] font-medium text-ink hover:underline"
          >
            Filter zurücksetzen
          </button>
        )}
      </div>
      <div className="grid gap-x-8 gap-y-5 md:grid-cols-2">
        <Chips label="Einordnung" options={meta.status} value={url.getAll("status")} onChange={(v) => url.set({ status: v })} />
        <Chips label="Kategorie" options={meta.categories} value={url.getAll("category")} onChange={(v) => url.set({ category: v })} />
        <Chips label="Portal" options={meta.portals} value={url.getAll("portal")} onChange={(v) => url.set({ portal: v })} />
        <BezirkSelect meta={meta} url={url} />
      </div>
    </div>
  );
}

function Range({ label, min, max, url, step = 1 }: {
  label: string; min: string; max: string; url: ReturnType<typeof useUrlState>; step?: number;
}) {
  const input = (key: string, placeholder: string) => (
    <input
      type="number"
      inputMode="decimal"
      step={step}
      min={0}
      defaultValue={url.get(key)}
      placeholder={placeholder}
      aria-label={`${label} ${placeholder}`}
      onBlur={(e) => e.target.value !== url.get(key) && url.set({ [key]: e.target.value || undefined })}
      onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
      className="input tabular !w-20 !px-2.5"
    />
  );
  return (
    <div className="flex items-center gap-1.5 text-sm">
      <span className="mr-1 font-medium">{label}</span>
      {input(min, "von")}–{input(max, "bis")}
    </div>
  );
}

function BezirkSelect({ meta, url }: { meta: Meta; url: ReturnType<typeof useUrlState> }) {
  const chosen = url.getAll("bezirk");
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-medium">Bezirk</span>
      <select
        value=""
        onChange={(e) => e.target.value && url.set({ bezirk: [...chosen, e.target.value] })}
        className="input"
      >
        <option value="">{chosen.length ? "weiteren Bezirk hinzufügen …" : "alle Bezirke"}</option>
        {meta.bezirke.filter((b) => !chosen.includes(b)).map((b) => (
          <option key={b}>{b}</option>
        ))}
      </select>
      {chosen.length > 0 && (
        <div className="mt-1.5 flex flex-wrap gap-1">
          {chosen.map((b) => (
            <button
              key={b}
              type="button"
              onClick={() => url.set({ bezirk: chosen.filter((x) => x !== b) })}
              className="min-h-9 rounded-lg bg-ink px-3.5 text-sm font-medium text-bg hover:opacity-85"
              aria-label={`${b} entfernen`}
            >
              {b} ×
            </button>
          ))}
        </div>
      )}
    </label>
  );
}
