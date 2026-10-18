"use client";
// Small presentational building blocks shared by all pages.
import clsx from "clsx";
import { AlertTriangle, Check, CircleHelp, Loader2, X } from "lucide-react";
import { type ReactNode, useEffect } from "react";
import { STATUS_COLOR } from "@/lib/palette";
import type { Status } from "@/lib/types";

export function PageHeader({ title, lead, children }: { title: string; lead?: ReactNode; children?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">{title}</h1>
        {lead && <p className="mt-1.5 text-sm text-muted sm:text-base">{lead}</p>}
      </div>
      {children}
    </div>
  );
}

export function Card({ title, note, className, children }: {
  title?: ReactNode; note?: ReactNode; className?: string; children: ReactNode;
}) {
  return (
    <section className={clsx("rounded-xl border border-border bg-surface p-4 sm:p-5", className)}>
      {title && <h2 className="text-base font-semibold">{title}</h2>}
      {note && <p className="mt-0.5 text-xs text-muted">{note}</p>}
      <div className={clsx(title && "mt-4")}>{children}</div>
    </section>
  );
}

export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <div className="text-xs font-medium uppercase tracking-wide text-muted">{label}</div>
      <div className="tabular mt-1 text-2xl font-semibold sm:text-3xl">{value}</div>
      {sub && <div className="mt-0.5 text-xs text-muted">{sub}</div>}
    </div>
  );
}

const STATUS_ICON = { likely_over: AlertTriangle, uncertain: CircleHelp, likely_compliant: Check };

/** Status always as icon + label, never colour alone. */
export function StatusBadge({ status, label, title, compact }: {
  status: Status; label: string; title?: string; compact?: boolean;
}) {
  const Icon = STATUS_ICON[status];
  return (
    <span
      className="inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium"
      style={{ background: `${STATUS_COLOR[status]}1f`, color: "rgb(var(--ink))" }}
      title={title ?? label}
    >
      <Icon size={12} style={{ color: STATUS_COLOR[status] }} aria-hidden />
      {compact ? <span className="sr-only">{label}</span> : label}
    </span>
  );
}

export function ProbabilityBar({ value }: { value: number | null }) {
  if (value === null) return <span className="text-muted">–</span>;
  const status: Status = value >= 0.9 ? "likely_over" : value <= 0.1 ? "likely_compliant" : "uncertain";
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-subtle">
        <div className="h-full rounded-full" style={{ width: `${value * 100}%`, background: STATUS_COLOR[status] }} />
      </div>
      <span className="tabular whitespace-nowrap text-right text-xs">{Math.round(value * 100)} %</span>
    </div>
  );
}

export function Segmented<T extends string>({ options, value, onChange, label }: {
  options: { key: T; label: ReactNode }[]; value: T; onChange: (v: T) => void; label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-lg border border-border bg-subtle p-0.5">
      {options.map((o) => (
        <button
          key={o.key}
          type="button"
          role="radio"
          aria-checked={value === o.key}
          onClick={() => onChange(o.key)}
          className={clsx(
            "flex items-center gap-1.5 whitespace-nowrap rounded-md px-3 py-1 text-sm transition-colors",
            value === o.key ? "bg-surface font-medium shadow-sm" : "text-muted hover:text-ink",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Multi-select as toggle chips; empty selection means "all". */
export function Chips({ label, options, value, onChange }: {
  label: string; options: { key: string; label: string }[]; value: string[]; onChange: (v: string[]) => void;
}) {
  const toggle = (key: string) =>
    onChange(value.includes(key) ? value.filter((k) => k !== key) : [...value, key]);
  return (
    <fieldset>
      <legend className="mb-1 text-xs font-medium text-muted">{label}</legend>
      <div className="flex flex-wrap gap-1.5">
        {options.map((o) => {
          const on = value.includes(o.key);
          return (
            <button
              key={o.key}
              type="button"
              aria-pressed={on}
              onClick={() => toggle(o.key)}
              className={clsx(
                "rounded-full border px-2.5 py-0.5 text-xs transition-colors",
                on ? "border-accent bg-accent/10 font-medium text-ink" : "border-border text-muted hover:text-ink",
              )}
            >
              {o.label}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

export function Loading({ label = "Lade Daten …" }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 py-10 text-sm text-muted">
      <Loader2 size={16} className="animate-spin" aria-hidden /> {label}
    </div>
  );
}

export function ErrorBox({ error }: { error: Error }) {
  return (
    <div role="alert" className="rounded-xl border border-over/40 bg-over/10 p-4 text-sm">
      <strong>Daten konnten nicht geladen werden.</strong> Läuft die API (<code>make api</code>)?
      <div className="mt-1 text-xs text-muted">{error.message}</div>
    </div>
  );
}

/** Right-hand slide-over panel; closes on Escape and on the backdrop. */
export function Drawer({ open, onClose, title, children }: {
  open: boolean; onClose: () => void; title: ReactNode; children: ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  return (
    <div className={clsx("fixed inset-0 z-40", !open && "pointer-events-none")} aria-hidden={!open}>
      <div
        className={clsx("absolute inset-0 bg-black/30 transition-opacity", open ? "opacity-100" : "opacity-0")}
        onClick={onClose}
      />
      <aside
        role="dialog"
        aria-modal="true"
        className={clsx(
          "absolute right-0 top-0 flex h-full w-full max-w-xl flex-col border-l border-border bg-surface shadow-2xl transition-transform duration-200",
          open ? "translate-x-0" : "translate-x-full",
        )}
      >
        <div className="flex items-start justify-between gap-3 border-b border-border p-4">
          <div className="min-w-0 flex-1">{title}</div>
          <button type="button" aria-label="Schließen" onClick={onClose} className="rounded-md p-1.5 hover:bg-subtle">
            <X size={18} />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-4">{children}</div>
      </aside>
    </div>
  );
}
