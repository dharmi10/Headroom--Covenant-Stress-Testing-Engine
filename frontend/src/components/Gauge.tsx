/* The headroom gauge.
 *
 * The cushion is the gap between where the borrower is and where the covenant
 * breaks, so it is drawn as exactly that: one linear scale, the measured ratio
 * as a bar, the threshold as a rule the bar can cross, and the distance
 * between them annotated with the figure it represents.
 *
 * Nothing here computes a covenant figure. Every number it displays is a
 * string the backend already decided; this file only decides where on a scale
 * to put it, so a rounding choice here cannot move a verdict. Where the
 * backend could not produce a ratio the gauge renders nothing at all rather
 * than drawing an empty scale that implies a measurement was taken.
 */

import type { CovenantResult } from "../api";
import { percent, ratio } from "../format";

export function Gauge({
  covenant,
  tone = "paper",
}: {
  covenant: CovenantResult;
  /** "ink" draws the same scale on the dark finding field. */
  tone?: "paper" | "ink";
}) {
  const ratioValue = Number(covenant.ratio);
  const limitValue = Number(covenant.threshold);
  if (
    covenant.ratio === null ||
    covenant.threshold === null ||
    !Number.isFinite(ratioValue) ||
    !Number.isFinite(limitValue) ||
    limitValue <= 0
  ) {
    return null;
  }

  const isMax = covenant.covenant_type === "max_ratio";
  const breached = covenant.verdict === "BREACH";

  // One scale for the whole gauge, with room past the furthest mark so a bar
  // that crosses its threshold is visibly past it rather than clipped at the
  // end of the track.
  const scale = Math.max(ratioValue, limitValue) * 1.18;
  const pct = (value: number) => Math.max(0, Math.min(100, (value / scale) * 100));

  const atRatio = pct(ratioValue);
  const atLimit = pct(limitValue);
  const spanFrom = Math.min(atRatio, atLimit);
  const spanTo = Math.max(atRatio, atLimit);
  // Below this the label will not fit between its two end marks, so it is
  // dropped from the scale and the figure is stated in the note instead.
  const spanWide = spanTo - spanFrom > 16;

  return (
    <div className={tone === "ink" ? "gauge on-ink" : "gauge"}>
      <div className="gauge-head">
        <div className="gauge-title">
          {covenant.covenant_name ?? covenant.covenant_id}
          <span>
            {isMax
              ? "the borrower stays at or below the cap"
              : "the borrower stays at or above the floor"}
          </span>
        </div>
        <div className="gauge-legend">
          Measured on the agreement&rsquo;s own terms, before any scenario removes an add-back
        </div>
      </div>

      <div
        className="gauge-track"
        role="img"
        aria-label={
          ratio(covenant.ratio) +
          " against a " +
          ratio(covenant.threshold) +
          (isMax ? " cap, " : " floor, ") +
          (covenant.cushion ? percent(covenant.cushion) + " of cushion" : "cushion not computed")
        }
      >
        {/* Only for a maximum ratio, where the track past the cap is empty and
            would otherwise read as room the borrower still has. On a minimum
            ratio the breach zone runs from zero to the floor, where the bar
            already sits, so shading it would say nothing the floor rule and
            the note below do not already say. */}
        {isMax ? (
          <div className="gauge-beyond" style={{ left: atLimit + "%" }}>
            <span>breach above here</span>
          </div>
        ) : null}
        <div
          className={breached ? "gauge-fill over" : "gauge-fill"}
          style={{ width: atRatio + "%" }}
        />
        <div className="gauge-limit" style={{ left: atLimit + "%" }} />
        {covenant.cushion && spanWide ? (
          <div
            className="gauge-span"
            style={{ left: spanFrom + "%", width: spanTo - spanFrom + "%" }}
          >
            <b>{percent(covenant.cushion)} cushion</b>
          </div>
        ) : null}
      </div>

      <div className="gauge-ticks">
        <div className="gauge-tick at-zero">
          <b>0.00x</b>
        </div>
        <div className="gauge-tick" style={{ left: atRatio + "%" }}>
          <b>{ratio(covenant.ratio)}</b>
          <em>measured</em>
        </div>
        <div className="gauge-tick at-limit" style={{ left: atLimit + "%" }}>
          <b>{ratio(covenant.threshold)}</b>
          <em>{isMax ? "covenant cap" : "covenant floor"}</em>
        </div>
      </div>

      {covenant.cushion ? (
        <p className="gauge-note">
          Covenant EBITDA could fall by {percent(covenant.cushion)}, with{" "}
          {isMax ? "net debt" : "interest"} held where it is, before this covenant breaks.
          {!spanWide ? " The cushion is too narrow to label on the scale above." : null}
        </p>
      ) : null}
    </div>
  );
}
