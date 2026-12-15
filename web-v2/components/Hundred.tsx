"use client";
// 100 thin columns, one per 100 assessed regular flats, from the cheapest to the most expensive
// relative to the local comparative rent. The line is the legal limit (1.1×).
import { useInView } from "motion/react";
import Link from "next/link";
import { type CSSProperties, type PointerEvent, type ReactNode, useMemo, useRef, useState } from "react";
import { Num } from "@/components/ui";
import { num } from "@/lib/format";
import { STATUS_ORDER } from "@/lib/palette";
import type { Status } from "@/lib/types";

const LIMIT = 1.1;

/** Typical value of the k-th of n equal parts of a group (single outliers do not count). */
const pick = (parts: number[], k: number, n: number) => parts[Math.floor(((k + 0.5) / n) * parts.length)];

export function Hundred({ counts, quantiles, statusLabel, note }: {
  counts: Record<Status, number>;
  quantiles: Record<Status, number[]>;
  statusLabel: Record<Status, string>;
  note: ReactNode;
}) {
  const chart = useRef<HTMLDivElement>(null);
  const seen = useInView(chart, { once: true, amount: 0.4 });
  const [focus, setFocus] = useState<Status | null>(null);
  const [active, setActive] = useState<number | null>(null);

  const flats = useMemo(
    () =>
      STATUS_ORDER.flatMap((status) =>
        quantiles[status].length
          ? Array.from({ length: counts[status] }, (_, k) => ({ status, ratio: pick(quantiles[status], k, counts[status]) }))
          : [],
      ).sort((a, b) => a.ratio - b.ratio),
    [counts, quantiles],
  );
  const top = Math.max(LIMIT, ...flats.map((f) => f.ratio)) * 1.02;
  const current = active === null ? null : flats[active];

  const onPointerMove = (e: PointerEvent<HTMLDivElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const at = Math.floor(((e.clientX - box.left) / box.width) * flats.length);
    setActive(Math.min(Math.max(at, 0), flats.length - 1));
  };

  return (
    <section
      className="hundred wide relative isolate mt-3 overflow-hidden rounded-[2rem] text-[#f4f1e6]"
      data-on={seen || undefined}
      data-focus={focus ?? undefined}
    >
      <div className="mx-auto max-w-[80rem] px-[var(--gutter)] pb-10 pt-14 sm:pb-12 sm:pt-20">
        <h2 className="relative z-10 max-w-xl text-2xl font-semibold leading-tight tracking-tight sm:text-4xl sm:leading-[1.12]">
          <span className="tabular -mb-3 -ml-1 block text-[7rem] leading-none tracking-tighter sm:-mb-6 sm:-ml-2 sm:text-[12rem]">
            <Num value={seen ? counts.likely_over : 0} />
          </span>
          out of 100 assessed flats are likely over the legal limit
        </h2>

        <div
          ref={chart}
          role="img"
          aria-label={`100 flats sorted by rent: ${STATUS_ORDER.map((c) => `${counts[c]} ${statusLabel[c]}`).join(", ")}. The limit is 1.1 times the local comparative rent.`}
          className="relative mt-10 h-64 touch-pan-y sm:-mt-48 sm:h-[27rem]"
          onPointerMove={onPointerMove}
          onPointerDown={onPointerMove}
          onPointerLeave={() => setActive(null)}
        >
          <div className="absolute inset-0 flex items-end gap-px sm:gap-[3px]">
            {flats.map((f, i) => (
              <div key={i} className="flex h-full flex-1 items-end">
                <div
                  className="hundred-bar w-full"
                  data-status={f.status}
                  data-active={active === i || undefined}
                  style={{
                    height: `${(f.ratio / top) * 100}%`,
                    ["--i" as string]: i,
                    ["--limit" as string]: `${(LIMIT / f.ratio) * 100}%`,
                  } as CSSProperties}
                />
              </div>
            ))}
          </div>
          <div className="hundred-line pointer-events-none absolute inset-x-0 border-t border-[#f4f1e6]/70" style={{ bottom: `${(LIMIT / top) * 100}%` }}>
            <span className="absolute bottom-2 left-0 whitespace-nowrap text-sm font-medium">Legal limit: 1.1×<span className="hidden sm:inline"> comparative rent</span></span>
          </div>
          {current && active !== null && (
            <div
              className="pointer-events-none absolute z-10 w-48 rounded-xl bg-[#f4f1e6] px-3.5 py-2.5 text-[13px] leading-snug text-[#0a1e1c]"
              style={{
                left: `clamp(0px, calc(${((active + 0.5) / flats.length) * 100}% - 6rem), calc(100% - 12rem))`,
                bottom: `min(calc(${(current.ratio / top) * 100}% + 0.75rem), calc(100% - 4rem))`,
              }}
            >
              <span className="tabular block text-lg font-semibold">{num(current.ratio, 2)}×</span>
              the comparative rent, {statusLabel[current.status]}
            </div>
          )}
        </div>

        <div className="mt-3 flex justify-between text-[13px] sm:text-sm text-[#f4f1e6]/75">
          <span>Furthest below the limit</span>
          <span>Furthest above the limit</span>
        </div>

        <div className="mt-8 grid gap-x-10 border-t border-[#f4f1e6]/15 sm:grid-cols-3" onMouseLeave={() => setFocus(null)}>
          {[...STATUS_ORDER].reverse().map((c) => (
            <Link
              key={c}
              href={`/explorer?category=regular&status=${c}`}
              onMouseEnter={() => setFocus(c)}
              onFocus={() => setFocus(c)}
              onBlur={() => setFocus(null)}
              className="group flex items-center gap-3 border-b border-[#f4f1e6]/15 py-4 sm:border-0 sm:pb-0 sm:pt-6"
            >
              <span className="hundred-key h-8 w-1.5" data-status={c} aria-hidden />
              <span className="tabular text-3xl font-semibold tracking-tight">{counts[c]}</span>
              <span className="text-base underline-offset-4 group-hover:underline">{statusLabel[c]}</span>
            </Link>
          ))}
        </div>
        <p className="mt-6 max-w-3xl text-sm text-[#f4f1e6]/75">{note}</p>
      </div>
    </section>
  );
}
