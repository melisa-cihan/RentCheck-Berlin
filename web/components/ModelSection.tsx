"use client";
// "What drives overpricing?": spatial-CV comparison, SHAP importance and effect directions.
import clsx from "clsx";
import { EffectBars, Legend, ValueBars } from "@/components/charts";
import { Card, SectionTitle } from "@/components/ui";
import { num } from "@/lib/format";
import { CATEGORICAL } from "@/lib/palette";
import type { ModelReport } from "@/lib/types";

const SCHEMES = ["räumlich (Bezirk)", "zufällig"];

export function ModelSection({ report }: { report: ModelReport }) {
  const models = Array.from(new Set(report.cv.map((r) => r.model)));
  const cell = (scheme: string, model: string) => report.cv.find((r) => r.cv === scheme && r.model === model);
  const best = report.cv
    .filter((r) => r.cv === SCHEMES[0])
    .reduce((a, b) => (b.r2 > a.r2 ? b : a));
  const range = Math.max(...report.effects.flatMap((e) => e.groups.map((g) => Math.abs(g.mean_shap))), 0.01);
  const [a, b, c] = report.importance.map((r) => r.label);
  const drivers = `${a}, ${b} und ${c}`;
  return (
    <section>
      <SectionTitle id="warum" title={`${drivers} hängen am stärksten mit der Überschreitung zusammen`}>
        Modell für das Verhältnis von Angebotsmiete zu Vergleichsmiete bei {num(report.n)} regulären Wohnungen. Was der Mietspiegel schon
        berücksichtigt (Wohnlage, Baualter, Größe), steckt bereits im Nenner – das Modell erklärt die Überschreitung{" "}
        <em>darüber hinaus</em>.
      </SectionTitle>
      <div className="mt-4 grid gap-4 lg:grid-cols-5">
        <Card
          className="lg:col-span-2"
          title="Modellvergleich"
          note="R² auf Bezirken, die das Modell nie gesehen hat (räumliche Kreuzvalidierung), und zum Vergleich auf zufälligen Teilmengen."
        >
          <table className="tabular w-full text-[15px]">
            <thead className="text-left text-[13px] text-muted">
              <tr>
                <th className="py-1 font-medium">Modell</th>
                <th className="py-1 text-right font-medium">R² räumlich</th>
                <th className="py-1 text-right font-medium">MAE</th>
                <th className="py-1 text-right font-medium">R² zufällig</th>
              </tr>
            </thead>
            <tbody>
              {models.map((m) => (
                <tr key={m} className={clsx("border-t border-border", m === best.model && "font-semibold")}>
                  <td className="py-2.5">{m}</td>
                  <td className="py-2.5 text-right">{num(cell(SCHEMES[0], m)?.r2, 2)}</td>
                  <td className="py-2.5 text-right">{num(cell(SCHEMES[0], m)?.mae, 2)}</td>
                  <td className="py-2.5 text-right text-muted">{num(cell(SCHEMES[1], m)?.r2, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-5 text-sm text-muted">
            Zufällige Teilmengen überschätzen die Güte, weil benachbarte Wohnungen in Training und Test landen. Gradient
            Boosting erklärt auch auf unbekannten Bezirken mehr als das lineare Modell.
          </p>
        </Card>
        <Card className="lg:col-span-3" title="Wichtigste Einflussgrößen" note="Mittlerer Betrag des SHAP-Werts: wie stark ein Merkmal die Vorhersage im Schnitt verschiebt (Verhältnispunkte).">
          <ValueBars
            rows={report.importance.slice(0, 10).map((r) => ({ key: r.feature, label: r.label, value: r.mean_abs_shap }))}
            format={(v) => num(v, 3)}
          />
        </Card>
      </div>
      <Card className="mt-4" title="Richtung der Effekte" note="Mittlerer SHAP-Wert je Gruppe: rechts = erhöht das Verhältnis Miete/Vergleichsmiete, links = senkt es.">
        <div className="grid gap-x-8 gap-y-6 md:grid-cols-2 xl:grid-cols-3">
          {report.effects.map((e) => (
            <div key={e.feature}>
              <div className="mb-3 font-semibold">{e.label}</div>
              <EffectBars groups={e.groups} range={range} />
            </div>
          ))}
        </div>
        <div className="mt-4">
          <Legend
            items={[
              { label: "erhöht die Überschreitung", color: CATEGORICAL[1] },
              { label: "senkt die Überschreitung", color: CATEGORICAL[0] },
            ]}
          />
        </div>
      </Card>
    </section>
  );
}
