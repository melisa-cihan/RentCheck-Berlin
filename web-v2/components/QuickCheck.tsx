"use client";
// Start of the rent check on the home page. The entries stay in this browser tab (sessionStorage),
// so no address ends up in a URL.
import { ArrowRight } from "lucide-react";
import { useRouter } from "next/navigation";
import type { FormEvent, InputHTMLAttributes } from "react";
import { DEFAULTS, saveDraft } from "@/lib/checkDraft";

export function QuickCheck() {
  const router = useRouter();
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const text = (name: string) => String(data.get(name) ?? "").trim();
    saveDraft({
      ...DEFAULTS,
      street: text("street"),
      number: text("number"),
      plz: text("plz"),
      area_m2: Number(text("area")),
      year_built: Number(text("year")),
      rent_cold: Number(text("rent")),
    });
    router.push("/rent-check");
  };
  return (
    <form onSubmit={submit} aria-label="Check my rent" className="rounded-[1.75rem] bg-bg p-5 text-ink shadow-[0_30px_70px_-20px_rgb(var(--deep)/0.55)] sm:p-7">
      <div className="grid grid-cols-6 gap-x-3 gap-y-4">
        <Entry label="Street" name="street" required autoComplete="address-line1" placeholder="Holzmannstraße" className="col-span-4" />
        <Entry label="No." name="number" placeholder="10" className="col-span-2" />
        <Entry label="Postcode" name="plz" required inputMode="numeric" pattern="1[0-4][0-9]{3}" title="Berlin postcode" placeholder="12099" className="col-span-3" />
        <Entry label="Year built" name="year" required type="number" min={1800} max={2030} placeholder="1910" className="col-span-3" />
        <Entry label="Floor area" unit="m²" name="area" required type="number" step="any" min={10} max={500} placeholder="60" className="col-span-3" />
        <Entry label="Monthly cold rent" unit="€" name="rent" required type="number" step="any" min={1} max={20000} placeholder="950" className="col-span-3" />
      </div>
      <button type="submit" className="mt-6 flex h-12 w-full items-center justify-center gap-2 rounded-full bg-ink font-medium text-bg hover:opacity-85">
        Check my rent <ArrowRight size={18} aria-hidden />
      </button>
      <p className="mt-3 text-center text-sm text-muted">Free, no sign-up. Not legal advice.</p>
    </form>
  );
}

function Entry({ label, unit, className, ...input }: { label: string; unit?: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className={className}>
      <span className="mb-1.5 block text-sm font-medium">{label}</span>
      <span className="relative block">
        <input {...input} className="input tabular placeholder:text-muted/60" />
        {unit && <span aria-hidden className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-muted">{unit}</span>}
      </span>
    </label>
  );
}
