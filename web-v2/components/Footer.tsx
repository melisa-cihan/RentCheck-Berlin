import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-border pb-28 pt-10 lg:pb-10">
      <div className="mx-auto grid max-w-[80rem] gap-8 px-[var(--gutter)] text-sm text-muted md:grid-cols-[1.2fr_1fr_auto]">
        <div>
          <div className="text-base font-semibold text-ink">RentCheck Berlin</div>
          <p className="mt-2 max-w-sm">
            Master&apos;s project by Melisa Cihan, Berliner Hochschule für Technik. Own data collection, assessed with the
            Berlin Mietspiegel 2026.
          </p>
        </div>
        <p className="max-w-md">
          Not legal advice. “Likely over the limit” does not mean “illegal”: exemptions such as a higher previous rent or
          comprehensive modernisation are not visible in a listing.
        </p>
        <nav aria-label="More pages" className="flex flex-col gap-1">
          <Link href="/methodology" className="py-1 underline underline-offset-4 hover:text-ink">Methodology</Link>
          <Link href="/explorer" className="py-1 underline underline-offset-4 hover:text-ink">All flats</Link>
        </nav>
      </div>
    </footer>
  );
}
