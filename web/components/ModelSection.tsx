"use client";
// "What drives overpricing?": spatial-CV comparison, SHAP importance and effect directions.
import clsx from "clsx";
import { EffectBars, Legend, ValueBars } from "@/components/charts";
import { Card, SectionTitle } from "@/components/ui";
import { num } from "@/lib/format";
import { CATEGORICAL } from "@/lib/palette";
import type { ModelReport } from "@/lib/types";

const SCHEMES = ["spatial (district)", "random"];

export function ModelSection({ report }: { report: ModelReport }) {
  const models = Array.from(new Set(report.cv.map((r) => r.model)));
  const cell = (scheme: string, model: string) => report.cv.find((r) => r.cv === scheme && r.model === model);
  const best = report.cv
    .filter((r) => r.cv === SCHEMES[0])
    .reduce((a, b) => (b.r2 > a.r2 ? b : a));
  const range = Math.max(...report.effects.flatMap((e) => e.groups.map((g) => Math.abs(g.mean_shap))), 0.01);
  const [a, b, c] = report.importance.map((r) => r.label);
  const drivers = `${a}, ${b.toLowerCase()} and ${c.toLowerCase()}`;
  return (
    <section>
      <SectionTitle id="why" title={`${drivers} are most strongly linked to overpricing`}>
        Model of the ratio of asking rent to comparative rent for {num(report.n)} regular flats. What the Mietspiegel already
        prices in (location class, building age, size) is part of the comparative rent, so the model explains the excess{" "}
        <em>beyond</em> it.
      </SectionTitle>
      <div className="mt-4 grid gap-4 lg:grid-cols-5">
        <Card
          className="lg:col-span-2"
          title="Model comparison"
          note="R² on districts the model has never seen (spatial cross-validation) and, for comparison, on random subsets."
        >
          <table className="tabular w-full text-[15px]">
            <thead className="text-left text-[13px] text-muted">
              <tr>
                <th className="py-1 font-medium">Model</th>
                <th className="py-1 text-right font-medium">R² spatial</th>
                <th className="py-1 text-right font-medium">MAE</th>
                <th className="py-1 text-right font-medium">R² random</th>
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
            Random subsets overstate the quality because neighbouring flats end up in both training and test data. Gradient
            boosting also explains more than the linear model on unseen districts.
          </p>
        </Card>
        <Card className="lg:col-span-3" title="Most important factors" note="Mean absolute SHAP value: how far a feature moves the prediction on average (ratio points).">
          <ValueBars
            rows={report.importance.slice(0, 10).map((r) => ({ key: r.feature, label: r.label, value: r.mean_abs_shap }))}
            format={(v) => num(v, 3)}
          />
        </Card>
      </div>
      <Card className="mt-4" title="Direction of the effects" note="Mean SHAP value per group: right = raises the ratio of rent to comparative rent, left = lowers it.">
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
              { label: "raises the ratio", color: CATEGORICAL[1] },
              { label: "lowers the ratio", color: CATEGORICAL[0] },
            ]}
          />
        </div>
      </Card>
    </section>
  );
}
