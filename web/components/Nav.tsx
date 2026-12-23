"use client";
import clsx from "clsx";
import { Building2, Calculator, ChartBar, type LucideIcon, Map, Moon, NotebookText, Search, Sun } from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

const LINKS: { href: string; label: string; short?: string; icon: LucideIcon }[] = [
  { href: "/", label: "Home", icon: Building2 },
  { href: "/rent-check", label: "Rent check", icon: Calculator },
  { href: "/map", label: "Map", icon: Map },
  { href: "/explorer", label: "Flats", icon: Search },
  { href: "/insights", label: "Insights", icon: ChartBar },
  { href: "/methodology", label: "Methodology", short: "Methods", icon: NotebookText },
];

function Logo() {
  return (
    <svg viewBox="0 0 32 32" className="h-7 w-7" aria-hidden>
      <rect width="32" height="32" rx="7" fill="rgb(var(--ink))" />
      <path d="M9 9h5v6H9zM18 9h5v6h-5zM18 18h5v6h-5z" fill="rgb(var(--bg))" />
      <path d="M9 18h5v6H9z" fill="rgb(var(--over))" />
    </svg>
  );
}

/** Links on top on wide screens, a tab bar at the thumb on small ones. */
export function Nav() {
  const path = usePathname();
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const isActive = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));
  return (
    <>
      <header className="sticky top-0 z-30 border-b border-border bg-bg/85 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-[80rem] items-center justify-between gap-6 px-[var(--gutter)]">
          <Link href="/" className="flex shrink-0 items-center gap-2.5 rounded-lg text-[17px] font-semibold tracking-tight">
            <Logo /> RentCheck Berlin
          </Link>
          <nav aria-label="Main navigation" className="hidden items-center gap-1 lg:flex">
            {LINKS.map(({ href, label }) => (
              <Link
                key={href}
                href={href}
                aria-current={isActive(href) ? "page" : undefined}
                className={clsx(
                  "relative rounded-lg px-3.5 py-2 text-[15px] font-medium transition-colors",
                  isActive(href) ? "text-ink" : "text-muted hover:text-ink",
                )}
              >
                {isActive(href) && (
                  <motion.span
                    layoutId="nav-active"
                    className="absolute inset-0 rounded-lg bg-subtle"
                    transition={{ type: "spring", bounce: 0.18, duration: 0.45 }}
                  />
                )}
                <span className="relative">{label}</span>
              </Link>
            ))}
          </nav>
          <button
            type="button"
            aria-label="Switch colour scheme"
            onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
            className="grid h-11 w-11 place-items-center rounded-lg hover:bg-subtle"
          >
            {mounted && resolvedTheme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </div>
      </header>
      <nav
        aria-label="Main navigation"
        className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-6 border-t border-border bg-bg/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-lg lg:hidden"
      >
        {LINKS.map(({ href, label, short, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            aria-current={isActive(href) ? "page" : undefined}
            className={clsx(
              "flex h-16 flex-col items-center justify-center gap-1 text-[11px] font-medium",
              isActive(href) ? "text-ink" : "text-muted",
            )}
          >
            <Icon size={20} strokeWidth={isActive(href) ? 2.5 : 2} aria-hidden />
            {short ?? label}
          </Link>
        ))}
      </nav>
    </>
  );
}
