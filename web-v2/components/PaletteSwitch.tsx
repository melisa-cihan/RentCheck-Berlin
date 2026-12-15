"use client";
// Draft only: compare the colour sets live. Remove once one is chosen (and keep its values in globals.css).
import clsx from "clsx";
import { useEffect, useState } from "react";

const PALETTES = [
  { key: "dusk", label: "Dusk", colors: ["#92b2ec", "#f6b27a", "#10122e", "#2e408c"] },
  { key: "forest", label: "Forest", colors: ["#9ecdba", "#f0c88a", "#0a1e1c", "#18544a"] },
  { key: "gold", label: "Green, gold at night", colors: ["#9ecdba", "#ffc670", "#ffc670", "#18544a"] },
  { key: "orange", label: "Orange", colors: ["#f8a862", "#ffe0b0", "#2a1208", "#a84812"] },
  { key: "blaze", label: "Strong orange", colors: ["#ff6e18", "#ffc670", "#240c04", "#a42802"] },
];

/** The browser icon in the active colours: app/icon.svg (Forest) with its colours swapped. */
async function showIcon(key: string) {
  const link = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
  if (!link || link.dataset.palette === key) return;
  link.dataset.palette = key;
  let svg = await (await fetch("/icon.svg")).text();
  if (document.documentElement.dataset.palette !== key) return;
  const forest = PALETTES.find((p) => p.key === "forest")!.colors;
  PALETTES.find((p) => p.key === key)!.colors.forEach((c, i) => (svg = svg.replaceAll(forest[i], c)));
  link.href = `data:image/svg+xml,${encodeURIComponent(svg)}`;
}

export function PaletteSwitch() {
  const [active, setActive] = useState("forest");
  useEffect(() => {
    const wanted = new URLSearchParams(location.search).get("palette") ?? localStorage.getItem("palette");
    if (PALETTES.some((p) => p.key === wanted)) setActive(wanted!);
  }, []);
  useEffect(() => {
    document.documentElement.dataset.palette = active;
    showIcon(active);
    // Next.js puts a fresh icon link into the head on every page change.
    const observer = new MutationObserver(() => showIcon(active));
    observer.observe(document.head, { childList: true });
    return () => observer.disconnect();
  }, [active]);
  return (
    <div role="radiogroup" aria-label="Colour set" className="flex rounded-full bg-surface p-0.5 sm:gap-1 sm:p-1">
      {PALETTES.map((p) => (
        <button
          key={p.key}
          type="button"
          role="radio"
          aria-checked={active === p.key}
          aria-label={p.label}
          title={p.label}
          onClick={() => {
            setActive(p.key);
            localStorage.setItem("palette", p.key);
          }}
          className={clsx("grid h-6 w-[1.1rem] place-items-center sm:h-8 sm:w-8 rounded-full", active === p.key && "bg-bg ring-1 ring-ink")}
        >
          <span className="h-3.5 w-3.5 rounded-full sm:h-5 sm:w-5" style={{ background: `radial-gradient(circle at 30% 25%, ${p.colors[0]} 35%, ${p.colors[1]} 65%, ${p.colors[2]})` }} />
        </button>
      ))}
    </div>
  );
}
