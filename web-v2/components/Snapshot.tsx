"use client";
// The main finding next to the key figures, directly on the page: no box, so the header stays the
// only large coloured area.
import clsx from "clsx";
import Link from "next/link";
import { type ReactNode, useState } from "react";
import { STATUS_COLOR, STATUS_ORDER } from "@/lib/palette";
import type { Status } from "@/lib/types";

export interface Figure {
  value: string;
  text: string;
}

const SIZE = ["text-[2.5rem] leading-[1.1] sm:text-[2.75rem] sm:leading-[1.1]", "text-4xl", "text-3xl"];

/** Shares as whole percentages that add up to 100 (largest remainder). */
export function toHundred(share: Record<Status, number>): Record<Status, number> {
  const parts = STATUS_ORDER.map((s) => ({ s, floor: Math.floor(share[s] * 100), rest: (share[s] * 100) % 1 }));
  let left = 100 - parts.reduce((sum, p) => sum + p.floor, 0);
  for (const p of [...parts].sort((a, b) => b.rest - a.rest)) {
    if (left-- <= 0) break;
    p.floor += 1;
  }
  return Object.fromEntries(parts.map((p) => [p.s, p.floor])) as Record<Status, number>;
}

export function Snapshot({ counts, statusLabel, figures, note }: {
  counts: Record<Status, number>;
  statusLabel: Record<Status, string>;
  /** Most important first: the size goes down. */
  figures: Figure[];
  note: ReactNode;
}) {
  const [focus, setFocus] = useState<Status | null>(null);
  const href = (c: Status) => `/explorer?category=regular&status=${c}`;
  const faded = (c: Status) => focus !== null && focus !== c && "opacity-25";
  return (
    <section className="grid mb-16 mt-12 gap-y-10 sm:mt-[4.5rem] lg:grid-cols-[minmax(0,1fr)_minmax(0,24rem)]">
      <div className="lg:pr-16">
        <h2 className="text-2xl font-semibold leading-tight tracking-tight sm:text-4xl sm:leading-[1.12]">
          <span className="tabular -ml-1 mb-3 block text-[5rem] leading-[0.9] tracking-tighter sm:text-[6.5rem]">
            {counts.likely_over}%
          </span>
          <span className="block max-w-lg">of assessed regular flats are likely over the legal limit</span>
        </h2>
        <div onMouseLeave={() => setFocus(null)}>
          {/* Same links as the list below, so screen readers and the keyboard skip the bar. */}
          <div aria-hidden className="mt-8 flex h-7 gap-0.5 overflow-hidden rounded-lg">
            {STATUS_ORDER.map((c) => (
              <Link
                key={c}
                href={href(c)}
                tabIndex={-1}
                onMouseEnter={() => setFocus(c)}
                className={clsx("transition-opacity", faded(c))}
                style={{ width: `${counts[c]}%`, background: STATUS_COLOR[c] }}
              />
            ))}
          </div>
          <ul className="mt-4 flex flex-col gap-x-8 gap-y-2 sm:flex-row sm:flex-wrap">
            {STATUS_ORDER.map((c) => (
              <li key={c}>
                <Link
                  href={href(c)}
                  onMouseEnter={() => setFocus(c)}
                  onFocus={() => setFocus(c)}
                  onBlur={() => setFocus(null)}
                  className="group flex items-center gap-2.5 rounded py-1"
                >
                  <span className="h-3 w-3 rounded-[4px]" style={{ background: STATUS_COLOR[c] }} aria-hidden />
                  <span className="tabular text-lg font-semibold">{counts[c]}%</span>
                  <span className="underline-offset-4 group-hover:underline">{statusLabel[c]}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
        <p className="mt-6 max-w-xl text-sm text-muted">{note}</p>
      </div>

      <dl className="flex flex-col divide-y divide-border border-t border-border lg:justify-between lg:border-l lg:border-t-0 lg:pl-16">
        {figures.map((f, i) => (
          <div key={f.text} className="flex flex-col-reverse justify-end py-5 lg:first:pt-0 lg:last:pb-0">
            <dt className="mt-1.5 text-base text-muted">{f.text}</dt>
            <dd className={clsx("tabular font-semibold tracking-tight", SIZE[i])}>{f.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
