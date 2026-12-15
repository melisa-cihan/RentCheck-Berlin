import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-border pb-28 pt-10 lg:pb-10">
      <div className="mx-auto grid max-w-[80rem] gap-8 px-[var(--gutter)] text-sm text-muted md:grid-cols-[1.2fr_1fr_auto]">
        <div>
          <div className="text-base font-semibold text-ink">MietCheck Berlin</div>
          <p className="mt-2 max-w-sm">
            Masterprojekt von Melisa Cihan, Berliner Hochschule für Technik. Eigene Erhebung, bewertet nach dem Berliner
            Mietspiegel 2026.
          </p>
        </div>
        <p className="max-w-md">
          Keine Rechtsberatung. „Wahrscheinlich über der Grenze“ heißt nicht „unzulässig“: Ausnahmen wie Vormiete oder
          umfassende Modernisierung stehen in keinem Inserat.
        </p>
        <nav aria-label="Weitere Seiten" className="flex flex-col gap-1">
          <Link href="/methodik" className="py-1 underline underline-offset-4 hover:text-ink">Methodik</Link>
          <Link href="/explorer" className="py-1 underline underline-offset-4 hover:text-ink">Alle Wohnungen</Link>
        </nav>
      </div>
    </footer>
  );
}
