/* What earning less does to a covenant, drawn.
 *
 * The table beside this says the same thing in figures; the line says it in a
 * shape, which is how a reader sees at a glance whether the covenant is a
 * cliff edge or a long way off. The threshold is drawn as the rule the line
 * is climbing towards, and the break-even decline is marked on the axis.
 *
 * The line stops where the computed points stop. The break-even is a tick on
 * the axis rather than a continuation of the curve, because the engine
 * computed four points and drawing a fifth would be this file inventing a
 * measurement.
 */

import type { StressedCovenant } from "../api";
import { percent, ratio } from "../format";

const VIEW_W = 760;
const VIEW_H = 210;
const PAD = { top: 20, right: 92, bottom: 36, left: 54 };

export function StressCurve({ row }: { row: StressedCovenant }) {
  const threshold = Number(row.threshold);
  const base = Number(row.base_ratio);
  if (!Number.isFinite(threshold) || !Number.isFinite(base)) return null;

  const points = [
    { decline: 0, value: base, display: row.base_ratio, label: "as reported" },
    ...row.points
      .filter((point) => point.ratio !== null)
      .map((point) => ({
        decline: Number(point.decline),
        value: Number(point.ratio),
        display: point.ratio,
        label: point.decline_display,
      })),
  ].filter((point) => Number.isFinite(point.decline) && Number.isFinite(point.value));

  if (points.length < 2) return null;

  const breakeven = row.breakeven_decline === null ? null : Number(row.breakeven_decline);
  const lastDecline = points[points.length - 1].decline;
  const xMax = Math.max(lastDecline, breakeven ?? 0) * 1.1 || 1;
  const yMax = Math.max(threshold, ...points.map((point) => point.value)) * 1.14;

  const plotW = VIEW_W - PAD.left - PAD.right;
  const plotH = VIEW_H - PAD.top - PAD.bottom;
  const x = (value: number) => PAD.left + (value / xMax) * plotW;
  const y = (value: number) => PAD.top + plotH - (value / yMax) * plotH;

  const path = points.map((p, i) => (i ? "L" : "M") + x(p.decline) + " " + y(p.value)).join(" ");
  const isMax = row.covenant_type === "max_ratio";

  return (
    <div className="curve" role="img"
      aria-label={
        "From " + ratio(row.base_ratio) + " today to " +
        ratio(points[points.length - 1].display) + " after a " +
        percent(String(lastDecline), 0) + " fall in covenant EBITDA, against a " +
        ratio(row.threshold) + (isMax ? " cap" : " floor")
      }
    >
      <svg viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}>
        {/* The threshold, and the territory on the wrong side of it. */}
        <rect className="curve-breach" x={PAD.left} width={plotW}
          y={isMax ? PAD.top : y(threshold)}
          height={Math.max(0, isMax ? y(threshold) - PAD.top : PAD.top + plotH - y(threshold))} />
        <line className="curve-threshold" x1={PAD.left} x2={VIEW_W - PAD.right}
          y1={y(threshold)} y2={y(threshold)} />
        <text className="curve-threshold-label" x={VIEW_W - PAD.right + 8} y={y(threshold) + 4}>
          {ratio(row.threshold)} {isMax ? "cap" : "floor"}
        </text>

        <line className="curve-axis" x1={PAD.left} x2={VIEW_W - PAD.right}
          y1={PAD.top + plotH} y2={PAD.top + plotH} />

        <path className="curve-line" d={path} />

        {points.map((point) => (
          <g key={point.decline}>
            <circle className="curve-dot" cx={x(point.decline)} cy={y(point.value)} r="4" />
            <text className="curve-value" x={x(point.decline)} y={y(point.value) - 12}>
              {ratio(point.display)}
            </text>
            <text className="curve-tick" x={x(point.decline)} y={PAD.top + plotH + 18}>
              {point.decline === 0 ? "today" : "−" + Math.round(point.decline * 100) + "%"}
            </text>
          </g>
        ))}

        {breakeven !== null ? (
          <g className="curve-breakeven">
            <line x1={x(breakeven)} x2={x(breakeven)} y1={PAD.top + plotH - 9}
              y2={PAD.top + plotH + 5} />
            <text x={x(breakeven)} y={PAD.top + plotH + 18}>
              {percent(row.breakeven_decline, 1)} breaks it
            </text>
          </g>
        ) : null}
      </svg>
    </div>
  );
}
