/* The hypothetical operating stress.
 *
 * Kept visually and structurally apart from the S0-S3 ladder, because it
 * answers a different question. The ladder is a statement about the contract,
 * recalculated from the filed figures through the cap engine. This is a
 * sensitivity on the finished covenant metric: what if the borrower simply
 * earns less? The caveat the backend supplies is printed with it, every time,
 * and the heading says "hypothetical" before it says anything else.
 */

import type { OperatingStress, StressedCovenant } from "../api";
import { exact, percent, ratio } from "../format";
import { Verdict } from "./Verdict";
import { StressCurve } from "./StressCurve";

export function OperatingStressPanel({ stress }: { stress: OperatingStress }) {
  const byScenario = new Map<string, StressedCovenant[]>();
  for (const row of stress.covenants) {
    const rows = byScenario.get(row.scenario) ?? [];
    rows.push(row);
    byScenario.set(row.scenario, rows);
  }

  return (
    <section className="panel stress-hypothetical">
      <div className="panel-head">
        <div>
          <h2>
            Hypothetical operating stress
            <span className="hypothetical-tag">not a scenario</span>
          </h2>
          <p>
            What the covenants do if the borrower simply earns less. Covenant EBITDA is
            reduced by 10%, 20% and 30%; net debt and interest stay at the figures the
            filings report.
          </p>
        </div>
      </div>

      <div className="panel-body">
        <p className="notice">{stress.caveat}</p>

        {[...byScenario.entries()].map(([scenario, rows]) => (
          <div className="stress-group" key={scenario}>
            <h3>
              {scenario} <span className="muted">{rows[0]?.scenario_label}</span>
            </h3>
            {rows.map((row) => (
              <div className="stress-covenant" key={row.covenant_id}>
                <div className="stress-covenant-head">
                  <b>{row.covenant_name ?? row.covenant_id}</b>{" "}
                  <span className="muted small">
                    threshold {ratio(row.threshold)} &middot; today{" "}
                    {ratio(row.base_ratio)} ({row.base_verdict})
                  </span>
                  <span className="breakeven">
                    Breaks at a{" "}
                    <b>
                      {row.breakeven_decline === null
                        ? "—"
                        : percent(row.breakeven_decline, 1)}
                    </b>{" "}
                    decline
                  </span>
                </div>
                <StressCurve row={row} />
                <table>
                  <thead>
                    <tr>
                      <th>EBITDA decline</th>
                      <th className="num">Covenant EBITDA</th>
                      <th className="num">
                        {row.covenant_type === "max_ratio" ? "Leverage" : "Coverage"}
                      </th>
                      <th className="num">Cushion</th>
                      <th>Verdict</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="stress-base">
                      <td>none (as reported)</td>
                      <td className="num">{exact(row.base_ebitda)}</td>
                      <td className="num">{ratio(row.base_ratio)}</td>
                      <td className="num">{percent(row.base_cushion)}</td>
                      <td>
                        <Verdict verdict={row.base_verdict} />
                      </td>
                    </tr>
                    {row.points.map((point) => (
                      <tr key={point.decline}>
                        <td>&minus;{percent(point.decline, 0)}</td>
                        <td className="num">{exact(point.ebitda)}</td>
                        <td className="num">{ratio(point.ratio)}</td>
                        <td className="num">{percent(point.cushion)}</td>
                        <td>
                          <Verdict verdict={point.verdict} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
          </div>
        ))}

        <p className="small muted">
          The break-even decline is the cushion: for both covenant types the headroom in
          EBITDA terms, divided by covenant EBITDA, reduces to the cushion. At exactly that
          decline the covenant is not in breach &mdash; the test is satisfied with equality
          &mdash; and the cushion is zero, which reads as TIGHT.
        </p>
      </div>
    </section>
  );
}
