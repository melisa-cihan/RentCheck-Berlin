"use client";
// Small presentational building blocks shared by all pages.
import NumberFlow from "@number-flow/react";
import clsx from "clsx";
import { AlertTriangle, Check, CircleHelp, Loader2, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { type ReactNode, useEffect, useRef } from "react";
import { type Piece, Scene } from "@/components/Scene";
import { STATUS_COLOR, tint } from "@/lib/palette";
import type { Status } from "@/lib/types";
import { usePill } from "@/lib/usePill";

const HEADER_PIECES: Piece[] = [
  { shape: "arch", at: "-bottom-16 right-[24%] hidden h-56 w-40 md:block", turn: 12, light: "30% 30%", depth: 10 },
  { shape: "round", at: "-top-14 right-[12%] hidden h-44 w-44 md:block", light: "40% 20%", depth: 18 },
  { shape: "block", at: "-top-24 -right-14 h-32 w-32 sm:-bottom-20 sm:-right-10 sm:top-auto sm:h-64 sm:w-64", turn: -22, light: "20% 30%", depth: 14 },
];

export function PageHeader({ title, lead, children }: { title: string; lead?: ReactNode; children?: ReactNode }) {
  return (
    <Scene pieces={HEADER_PIECES} className="mb-8 mt-3 sm:mb-10">
      <div className="mx-auto flex max-w-[80rem] flex-wrap items-end justify-between gap-6 px-[var(--gutter)] pb-9 pt-12 sm:pb-12 sm:pt-16">
        <div className="max-w-2xl">
          <h1 className="text-4xl font-semibold leading-[1.05] tracking-tight sm:text-5xl">{title}</h1>
          {lead && <p className="mt-4 max-w-2xl lead text-base text-deep/80 sm:text-lg">{lead}</p>}
        </div>
        {children}
      </div>
    </Scene>
  );
}

export function SectionTitle({ id, title, children }: { id?: string; title: string; children?: ReactNode }) {
  return (
    <div id={id} className="mb-6 mt-16">
      <h2 className="max-w-3xl text-3xl font-semibold tracking-tight leading-tight sm:text-4xl">{title}</h2>
      {children && <p className="mt-3 max-w-2xl text-base text-muted">{children}</p>}
    </div>
  );
}

export function Card({ title, note, className, children }: {
  title?: ReactNode; note?: ReactNode; className?: string; children: ReactNode;
}) {
  return (
    <section className={clsx("min-w-0 rounded-[1.75rem] bg-surface p-5 sm:p-8", className)}>
      {title && <h3 className="text-xl font-semibold tracking-tight leading-snug">{title}</h3>}
      {note && <p className="mt-1.5 max-w-2xl text-sm text-muted">{note}</p>}
      <div className={clsx(title && "mt-5")}>{children}</div>
    </section>
  );
}

/** Number that rolls to its new value. */
export function Num({ value, digits = 0, prefix, suffix }: { value: number; digits?: number; prefix?: string; suffix?: string }) {
  return (
    <NumberFlow
      value={value}
      locales="en-GB"
      format={{ minimumFractionDigits: digits, maximumFractionDigits: digits }}
      prefix={prefix}
      suffix={suffix}
    />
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
      className="inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-1 text-[13px] font-medium"
      style={{ background: tint(STATUS_COLOR[status], 16) }}
      title={title ?? label}
    >
      <Icon size={14} strokeWidth={2.5} style={{ color: STATUS_COLOR[status] }} aria-hidden />
      {compact ? <span className="sr-only">{label}</span> : label}
    </span>
  );
}

export function ProbabilityBar({ value }: { value: number | null }) {
  if (value === null) return <span className="text-muted">–</span>;
  const status: Status = value >= 0.9 ? "likely_over" : value <= 0.1 ? "likely_compliant" : "uncertain";
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-16 overflow-hidden rounded-full bg-subtle">
        <div className="h-full rounded-full" style={{ width: `${value * 100}%`, background: STATUS_COLOR[status] }} />
      </div>
      <span className="tabular whitespace-nowrap text-right text-[13px]">{Math.round(value * 100)}%</span>
    </div>
  );
}

export function Segmented<T extends string>({ options, value, onChange, label }: {
  options: { key: T; label: ReactNode }[]; value: T; onChange: (v: T) => void; label: string;
}) {
  const { bar, pill } = usePill<HTMLDivElement>(value);
  return (
    <div ref={bar} role="radiogroup" aria-label={label} className="relative inline-flex max-w-full flex-wrap rounded-3xl bg-surface p-1">
      <span aria-hidden className="absolute left-0 top-0 rounded-full bg-hue/60 dark:bg-shade" style={pill} />
      {options.map((o) => (
        <button
          key={o.key}
          type="button"
          role="radio"
          aria-checked={value === o.key}
          data-pill={value === o.key || undefined}
          onClick={() => onChange(o.key)}
          className={clsx(
            "relative h-10 rounded-full px-4 text-[15px] font-medium transition-colors",
            value === o.key ? "text-ink" : "text-muted hover:text-ink",
          )}
        >
          <span className="relative flex items-center gap-1.5 whitespace-nowrap">{o.label}</span>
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
      <legend className="mb-1.5 text-sm font-medium">{label}</legend>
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
                "min-h-9 rounded-full border px-3 py-1.5 text-sm transition-colors",
                on ? "border-ink bg-ink font-medium text-bg" : "border-border hover:border-muted",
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

export function Loading({ label = "Loading data …" }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 py-16 text-base text-muted">
      <Loader2 size={16} className="animate-spin" aria-hidden /> {label}
    </div>
  );
}

export function ErrorBox({ error }: { error: Error }) {
  return (
    <div role="alert" className="my-8 rounded-2xl bg-over/10 p-5 text-base">
      <strong>The data could not be loaded.</strong> Is the API running (<code>make api</code>)?
      <div className="mt-1 text-xs text-muted">{error.message}</div>
    </div>
  );
}

/** Right-hand slide-over panel; closes on Escape and on the backdrop, focus stays inside. */
export function Drawer({ open, onClose, title, children }: {
  open: boolean; onClose: () => void; title: ReactNode; children: ReactNode;
}) {
  const panel = useRef<HTMLElement>(null);
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    if (!open) return;
    const opener = document.activeElement as HTMLElement | null;
    panel.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close.current();
      if (e.key !== "Tab" || !panel.current) return;
      const items = Array.from(panel.current.querySelectorAll<HTMLElement>("a[href], button"));
      const [first, last] = [items[0], items[items.length - 1]];
      const at = document.activeElement;
      if (e.shiftKey && (at === first || at === panel.current)) {
        e.preventDefault();
        last?.focus();
      } else if (!e.shiftKey && at === last) {
        e.preventDefault();
        first?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    document.documentElement.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.documentElement.style.overflow = "";
      opener?.focus();
    };
  }, [open]);
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-40">
          <motion.div
            className="absolute inset-0 bg-black/50"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
          <motion.aside
            ref={panel}
            tabIndex={-1}
            role="dialog"
            aria-modal="true"
            aria-label="Flat details"
            className="absolute inset-y-0 right-0 flex w-full max-w-2xl flex-col bg-bg outline-none sm:rounded-l-[2rem]"
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", bounce: 0, duration: 0.4 }}
          >
            <div className="flex items-start justify-between gap-3 p-5 sm:p-7 sm:pb-5">
              <div className="min-w-0 flex-1">{title}</div>
              <button
                type="button"
                aria-label="Close"
                onClick={onClose}
                className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-surface hover:bg-subtle"
              >
                <X size={20} />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto px-5 pb-10 sm:px-7">{children}</div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}
