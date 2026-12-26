/* Screen 1. How much protection does the lender actually have?
 *
 * Headroom is a measured gap, so the screen opens by drawing that gap at full
 * width on a dark field: the ratio the borrower is at, the covenant it is
 * measured against, and the distance between them. Everything below is quiet
 * evidence on paper. Boldness is spent once, here, and nowhere else.
 *
 * The reading line under the measurement is still a sentence, because that is
 * what an analyst writes in a credit memo and a row of tiles is not.
 */

import type { CovenantResult, DealStatus, RunResult, ScenarioResult } from "../api";
import { asOf, basisLabel, exact, money, percent, ratio } from "../format";
import { Gauge } from "../components/Gauge";
import { Ladder } from "../components/Ladder";
import { Verdict } from "../components/Verdict";
import { RiskPanel } from "../components/RiskPanel";
import { Bridge } from "../components/Bridge";
import { TraceValue } from "../components/Trace";

export function DealOverview({
  deal,
  run,
  onTraceEbitda,
  onTraceCovenant,
}: {
  deal: DealStatus;
  run: RunResult;
  onTraceEbitda: (scenario: ScenarioResult) => void;
  onTraceCovenant: (covenant: CovenantResult, scenario: ScenarioResult) => void;
}) {
  const contractual = run.scenarios.find((row) => row.id === "S0");
  const standard = run.scenarios.find((row) => row.id === "S3");
  const leverage = contractual?.covenants.find((row) => row.covenant_type === "max_ratio");
  const standardLeverage = standard?.covenants.find((row) => row.covenant_type === "max_ratio");
  const covenantIds = contractual?.covenants.map((row) => row.covenant_id) ?? [];

  return (
    <>
      <section className={"finding verdict-" + run.headline_verdict}>
        <header className="finding-head">
          <div>
            <h1>{deal.borrower || deal.entity_name}</h1>
            <p>
              Tested on the trailing twelve months to {asOf(run.test_date)}, against formula
              version {run.formula_version}
            </p>
          </div>
          <Verdict verdict={run.headline_verdict} />
        </header>

        {leverage && leverage.ratio ? (
          <div className="finding-measure">
            <div className="measure-figure">
              <b>{ratio(leverage.ratio)}</b>
              <span>
                {leverage.covenant_name ?? "net leverage"}, capped at{" "}
                {ratio(leverage.threshold)}
              </span>
            </div>
            {leverage.cushion ? (
              <div className="measure-gap">
                <b>{percent(leverage.cushion)}</b>
                <span>
                  covenant EBITDA could fall this far, with net debt held where it is,
                  before the covenant breaks
                </span>
              </div>
            ) : null}
            {contractual?.ebitda.ebitda ? (
              <div className="measure-stack">
                <b>{money(contractual.ebitda.ebitda)}</b>
                <span>
                  of covenant EBITDA, built from {money(contractual.ebitda.base)} of reported
                  net income
                </span>
              </div>
            ) : null}
          </div>
        ) : null}

        {leverage ? <Gauge covenant={leverage} tone="ink" /> : null}

        <p className="finding-read">{headline(run, leverage, standardLeverage)}</p>

        <dl className="finding-meta">
          {contractual?.ebitda.ebitda ? (
            <div>
              <dt>Covenant EBITDA</dt>
              <dd>
                <TraceValue onOpen={() => onTraceEbitda(contractual)}>
                  {exact(contractual.ebitda.ebitda)}
                </TraceValue>
              </dd>
            </div>
          ) : null}
          {run.aggressive_dependence ? (
            <div>
              <dt>Rests on aggressive add-backs</dt>
              <dd>{percent(run.aggressive_dependence)}</dd>
            </div>
          ) : null}
          {run.accepted_non_cash_share ? (
            <div>
              <dt>Rests on accepted non-cash charges</dt>
              <dd>{percent(run.accepted_non_cash_share)}</dd>
            </div>
          ) : null}
          {leverage?.debt_capacity ? (
            <div>
              <dt>Debt capacity under this covenant</dt>
              <dd>
                <TraceValue onOpen={() => onTraceCovenant(leverage, contractual!)}>
                  {exact(leverage.debt_capacity)}
                </TraceValue>
              </dd>
            </div>
          ) : null}
          <div>
            <dt>Reporting basis</dt>
            <dd>{basisLabel(run.reporting_basis)}</dd>
          </div>
        </dl>
      </section>

      <p className="disclaimer">
        These figures are an analyst&rsquo;s estimate built from public filings, not the
        borrower&rsquo;s official compliance numbers, and the scenarios show sensitivity to the
        adjustments the agreement permits rather than any claim about true earnings. Every
        figure is taken on one reporting basis &mdash; {basisLabel(run.reporting_basis)} &mdash;
        because a window that mixed a restatement with the figures it replaced would subtract
        numbers measured differently.
        {run.reporting_basis_note ? " " + run.reporting_basis_note : null}
      </p>

      {run.reasons.length > 0 ? (
        <div className="notice bad">
          {run.reasons.map((reason, index) => (
            <div key={index}>{reason.detail ?? reason.code}</div>
          ))}
        </div>
      ) : null}

      {contractual ? <Bridge scenario={contractual} onTrace={onTraceEbitda} /> : null}

      {run.risk_summary ? <RiskPanel summary={run.risk_summary} /> : null}

      {covenantIds.map((covenantId) => {
        const sample = contractual?.covenants.find((row) => row.covenant_id === covenantId);
        return (
          <section className="panel" key={covenantId}>
            <div className="panel-head">
              <div>
                <h2>{sample?.covenant_name ?? covenantId}</h2>
                <p>
                  {sample?.covenant_type === "max_ratio"
                    ? "Tested quarterly on the last four quarters combined; the borrower must stay at or below the threshold."
                    : "Tested quarterly on the last four quarters combined; the borrower must stay at or above the threshold."}
                </p>
              </div>
              <div className="small muted">
                Threshold {ratio(sample?.threshold ?? null)}, reported tight below{" "}
                {percent(run.tight_band, 0)} of cushion
              </div>
            </div>
            <div className="panel-body flush">
              <Ladder
                run={run}
                covenantId={covenantId}
                onTraceEbitda={onTraceEbitda}
                onTraceCovenant={onTraceCovenant}
                showSteps={false}
              />
            </div>
          </section>
        );
      })}
    </>
  );
}

function headline(
  run: RunResult,
  leverage: CovenantResult | undefined,
  standardLeverage: CovenantResult | undefined,
) {
  if (run.headline_verdict === "NOT_COMPUTABLE" || !leverage || !leverage.ratio) {
    return (
      <>
        The contractual test cannot be computed from public filings yet. The inputs it is
        missing are listed on the audit trail, and nothing has been assumed to be zero.
      </>
    );
  }
  const dependence = run.aggressive_dependence;
  if (!dependence) {
    return (
      <>
        The covenant is measured on the agreement&rsquo;s own terms, before any scenario
        removes an add-back.
      </>
    );
  }
  return (
    <>
      Of that covenant EBITDA, {percent(dependence)} rests on add-backs a lender would argue
      with and {percent(run.accepted_non_cash_share)} on non-cash charges a lender normally
      accepts.
      {standardLeverage?.ratio ? (
        <>
          {" "}
          Strip every aggressive adjustment and the ratio is {ratio(standardLeverage.ratio)},
          leaving {percent(standardLeverage.cushion)} of cushion.
        </>
      ) : null}
    </>
  );
}
