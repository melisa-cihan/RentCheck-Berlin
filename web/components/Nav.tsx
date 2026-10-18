"use client";
import clsx from "clsx";
import { Building2, Calculator, ChartBar, Map, Moon, NotebookText, Search, Sun } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

const LINKS = [
  { href: "/", label: "Überblick", icon: Building2 },
  { href: "/karte", label: "Karte", icon: Map },
  { href: "/mietcheck", label: "Mietcheck", icon: Calculator },
  { href: "/explorer", label: "Explorer", icon: Search },
  { href: "/insights", label: "Insights", icon: ChartBar },
  { href: "/methodik", label: "Methodik", icon: NotebookText },
];

export function Nav() {
  const path = usePathname();
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  return (
    <header className="sticky top-0 z-30 border-b border-border bg-surface/85 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-2.5 sm:px-6">
        <Link href="/" className="flex shrink-0 items-center gap-2 font-semibold">
          <span className="grid h-7 w-7 place-items-center rounded-md bg-accent text-sm text-white">M</span>
          <span className="hidden sm:inline">MietCheck Berlin</span>
        </Link>
        <nav className="flex min-w-0 flex-1 gap-1 overflow-x-auto">
          {LINKS.map(({ href, label, icon: Icon }) => {
            const active = href === "/" ? path === "/" : path.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                className={clsx(
                  "flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm transition-colors",
                  active ? "bg-subtle font-medium text-ink" : "text-muted hover:bg-subtle hover:text-ink",
                )}
              >
                <Icon size={15} aria-hidden />
                <span className="hidden md:inline">{label}</span>
                <span className="sr-only md:hidden">{label}</span>
              </Link>
            );
          })}
        </nav>
        <button
          type="button"
          aria-label="Farbschema wechseln"
          onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
          className="rounded-md p-2 text-muted hover:bg-subtle hover:text-ink"
        >
          {mounted && resolvedTheme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
        </button>
      </div>
    </header>
  );
}
