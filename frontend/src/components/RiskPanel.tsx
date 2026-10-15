/* The investment-risk panel.
 *
 * Evidence, not advice. It states contractual against conservative leverage,
 * how much of the cushion rests on aggressive add-backs, how far covenant
 * EBITDA could fall in each scenario before the covenant breaks, and which
 * clauses account for the fall. The closing line is a reading prompt chosen by
 * the backend from fixed templates - it never recommends an action.
 *
 * Nothing here computes a covenant figure. Every number is a string the
 * backend already decided, so a rounding choice in this file cannot move a
 * verdict.
 */

import type { RiskSummary } from "../api";
import { exact, money, percent, ratio } from "../format";
import { Verdict } from "./Verdict";

export function RiskPanel({ summary }: { summary: RiskSummary }) {
  const primary =
    summary.covenants.find((row) => row.covenant_type === "max_ratio") ??
    summary.covenants[0];

  return (
    <section className="panel risk-panel">
      <div className="panel-head">
        <div>
          <h2>Investment risk</h2>
          <p>
            How much of the cushion depends on the add-backs the agreement permits, and how
            far covenant EBITDA could fall before each covenant breaks.
          </p>
        </div>
        <div className="small muted">Evidence only &mdash; not a recommendation</div>
      </div>

      <div className="panel-body">
        <dl className="risk-figures">
          <div>
            <dt>Contractual leverage</dt>
            <dd className="risk-big">{ratio(primary?.contractual_ratio ?? null)}</dd>
            <dd className="small muted">
              S0, everything the agreement permits
              {primary?.threshold ? <> &middot; cap {ratio(primary.threshold)}</> : null}
            </dd>
          </div>
          <div>
            <dt>Conservative leverage</dt>
            <dd className="risk-big">{ratio(primary?.conservative_ratio ?? null)}</dd>
            <dd className="small muted">S3, standard and accepted non-cash only</dd>
          </div>
          <div>
            <dt>Aggressive adjustment dependence</dt>
            <dd className="risk-big">{percent(summary.aggressive_dependence, 2)}</dd>
            <dd className="small muted">
              (S0 &minus; S2) &divide; S0 &middot; accepted non-cash{" "}
              {percent(summary.accepted_non_cash_share, 1)} reported separately
            </dd>
          </div>
        </dl>

        {summary.covenants.map((covenant) => (
          <div className="risk-distance" key={covenant.covenant_id}>
            <h3>
              {covenant.covenant_name ?? covenant.covenant_id}
              <span className="muted small">
                {" "}
                &middot; distance to breach by scenario
              </span>
            </h3>
            <table>
              <thead>
                <tr>
                  <th>Scenario</th>
                  <th className="num">Covenant EBITDA</th>
                  <th className="num">Ratio</th>
                  <th className="num">EBITDA could fall by</th>
                  <th className="num">of which %</th>
                  <th>Verdict</th>
                </tr>
              </thead>
              <tbody>
                {covenant.distances.map((row) => (
                  <tr key={row.scenario}>
                    <td>
                      <b>{row.scenario}</b> <span className="muted">{row.label}</span>
                    </td>
                    <td className="num">{exact(row.ebitda)}</td>
                    <td className="num">{ratio(row.ratio)}</td>
                    <td className="num">{money(row.headroom_ebitda)}</td>
                    <td className="num">{percent(row.decline_to_breach, 1)}</td>
                    <td>
                      <Verdict verdict={row.verdict} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}

        {summary.drivers.length > 0 ? (
          <div className="risk-drivers">
            <h3>
              Clauses driving the deterioration
              <span className="muted small"> &middot; summed across the ladder</span>
            </h3>
            <table>
              <thead>
                <tr>
                  <th>Clause</th>
                  <th>Item</th>
                  <th className="num">Cost to covenant EBITDA</th>
                </tr>
              </thead>
              <tbody>
                {summary.drivers.map((driver) => (
                  <tr key={driver.component}>
                    <td>{driver.clause ? "Clause " + driver.clause : "—"}</td>
                    <td>{driver.item.replace(/_/g, " ")}</td>
                    <td className="num">{exact(driver.delta)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="small muted">
            No scenario removes a computable add-back, so no clause drives a fall in covenant
            EBITDA across the ladder.
          </p>
        )}

        <p className={"risk-prompt prompt-" + summary.prompt_code}>{summary.prompt}</p>
      </div>
    </section>
  );
}
