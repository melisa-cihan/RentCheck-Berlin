"use client";
// The research questions as panels: question, two compared values, link to the analysis.
import { ArrowRight } from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";
import { api } from "@/lib/api";
import { eurM2, num, pct } from "@/lib/format";
import { useApi } from "@/lib/useApi";

interface Panel {
  question: string;
  bars: { label: string; value: number; text: string }[];
  note: string;
  href: string;
  link: string;
}

export function QuestionPanels() {
  const insights = useApi(api.insights, []).data;
  const market = useApi(api.timeOnMarket, []).data;
  const history = useApi(api.history, []).data;
  const panels: Panel[] = [];

  const share = (rows: { key: string; share: number | null }[] | undefined, key: string) =>
    rows?.find((r) => r.key === key)?.share ?? null;
  const [pub, commercial, priv] = ["public", "commercial", "private"].map((k) => share(insights?.landlord, k));
  if (pub !== null && commercial !== null && priv !== null)
    panels.push({
      question: "Who is over the limit most often?",
      bars: [
        { label: "Private", value: priv, text: pct(priv) },
        { label: "Commercial", value: commercial, text: pct(commercial) },
        { label: "State-owned", value: pub, text: pct(pub) },
      ],
      note: "Share likely over the limit, by landlord type",
      href: "/insights#who",
      link: "All groups",
    });
  const ranked = [...(insights?.bezirk ?? [])].filter((b) => b.share !== null).sort((a, b) => b.share! - a.share!);
  if (ranked.length > 1) {
    const ends = [ranked[0], ranked[ranked.length - 1]];
    panels.push({
      question: "Where is the share highest?",
      bars: ends.map((b) => ({ label: b.label, value: b.share!, text: pct(b.share) })),
      note: "Districts with the highest and the lowest share",
      href: "/map",
      link: "Open the map",
    });
  }
  const [furnished, regular] = ["furnished", "regular"].map((k) => share(insights?.category, k));
  if (furnished !== null && regular !== null)
    panels.push({
      question: "Is “furnished” a loophole?",
      bars: [
        { label: "Furnished", value: furnished, text: pct(furnished) },
        { label: "Regular", value: regular, text: pct(regular) },
      ],
      note: "Share likely over the limit. No furniture surcharge deducted",
      href: "/insights#how-far",
      link: "See the distribution",
    });
  const [over, fine] = ["likely_over", "likely_compliant"].map(
    (k) => market?.by_class.find((g) => g.key === k)?.median_days ?? null,
  );
  if (over !== null && fine !== null) {
    const max = Math.max(over, fine);
    panels.push({
      question: "Do overpriced flats stay online longer?",
      bars: [
        { label: "Over the limit", value: over / max, text: `${num(over, 1)} days` },
        { label: "Compliant", value: fine / max, text: `${num(fine, 1)} days` },
      ],
      note: "ImmoScout24: median time until the listing disappears, preliminary",
      href: "/insights#market",
      link: "See the curves",
    });
  }
  const then = history?.yearly.find((y) => y.year === history.base_year);
  const now = history?.yearly.at(-1);
  if (then && now)
    panels.push({
      question: `What has changed since ${then.year}?`,
      bars: [
        { label: then.year, value: then.median / now.median, text: eurM2(then.median) },
        { label: now.year, value: 1, text: eurM2(now.median) },
      ],
      note: "Median asking rent on ImmoScout24",
      href: "/insights#history",
      link: "See the trend",
    });

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-6">
      {panels.map((p, i) => (
        <Link
          key={p.href}
          href={p.href}
          className={`group flex flex-col rounded-[1.75rem] bg-surface p-6 transition-colors hover:bg-subtle sm:p-8 ${i < 3 ? "lg:col-span-2" : "lg:col-span-3"} ${
            i === panels.length - 1 && panels.length % 2 ? "md:col-span-2 lg:col-span-3" : ""
          }`}
        >
          <h3 className="text-2xl font-semibold tracking-tight leading-tight">{p.question}</h3>
          <div className="mb-5 mt-6 space-y-3">
            {p.bars.map((b, j) => (
              <div key={b.label}>
                <div className="flex items-baseline justify-between gap-3 text-[15px]">
                  <span className="truncate">{b.label}</span>
                  <strong className="tabular whitespace-nowrap text-xl">{b.text}</strong>
                </div>
                <div className="mt-1.5 h-3 rounded-full bg-border/70">
                  <motion.div
                    className="h-full origin-left rounded-full bg-gradient-to-r from-shade to-hue"
                    style={{ width: `${Math.max(b.value * 100, 2)}%` }}
                    initial={{ scaleX: 0 }}
                    whileInView={{ scaleX: 1 }}
                    viewport={{ once: true }}
                    transition={{ duration: 0.7, delay: j * 0.08, ease: [0.2, 0.8, 0.2, 1] }}
                  />
                </div>
              </div>
            ))}
          </div>
          <p className="text-sm text-muted">{p.note}</p>
          <span className="mt-auto inline-flex items-center gap-1.5 pt-5 text-[15px] font-semibold">
            {p.link} <ArrowRight size={17} className="transition-transform group-hover:translate-x-1" />
          </span>
        </Link>
      ))}
    </div>
  );
}
