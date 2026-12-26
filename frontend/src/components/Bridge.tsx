/* The climb from reported earnings to covenant EBITDA.
 *
 * This is the whole argument of the product in one picture: the borrower
 * reported 191.9m of net income and the agreement turns it into 894.0m of
 * covenant EBITDA. A waterfall is the only honest shape for it, because each
 * add-back is a separate permission granted by a separate clause, and the
 * reader needs to see which clause did the lifting.
 *
 * Nothing here computes a covenant figure. Every amount printed is a string
 * the backend already decided; the running total exists only to decide where
 * a rectangle starts on the canvas, and the closing column prints the
 * backend's own total rather than this file's sum of the parts.
 */

import type { ScenarioResult } from "../api";
import { exact, itemLabel, money } from "../format";

const VIEW_W = 980;
const VIEW_H = 300;
const PAD_TOP = 34;
const PAD_BOTTOM = 64;
const PAD_LEFT = 8;
const PAD_RIGHT = 8;

/** How the agreement's own classification is drawn. Three weights of ink for
 *  the uncontested climb, and the contested amount hatched so it is legible
 *  as the thing a lender would argue with even in a photocopy. */
/** Break a column's name onto as many lines as its band allows. */
function wrap(text: string, perLine: number): string[] {
  const lines: string[] = [];
  let line = "";
  for (const word of text.split(" ")) {
    if (line && (line + " " + word).length > perLine) {
      lines.push(line);
      line = word;
    } else {
      line = line ? line + " " + word : word;
    }
  }
  if (line) lines.push(line);
  return lines;
}

function toneOf(category: string): "earnings" | "noncash" | "contested" {
  if (category === "standard") return "earnings";
  if (category === "accepted_non_cash") return "noncash";
  return "contested";
}

const TONE_NOTE: Record<string, string> = {
  earnings: "Earnings and the standard EBITDA build-up",
  noncash: "Non-cash charges a lender normally accepts",
  contested: "Add-backs a lender would argue with",
};

export function Bridge({
  scenario,
  onTrace,
}: {
  scenario: ScenarioResult;
  onTrace: (scenario: ScenarioResult) => void;
}) {
  const steps = scenario.ebitda.components
    .filter((row) => row.contribution !== null && Number(row.contribution) !== 0)
    .map((row) => ({
      item: row.item,
      clause: row.clause,
      amount: Number(row.contribution),
      display: row.contribution as string,
      tone: toneOf(row.effective_category),
      reclassified: row.effective_category !== row.category,
    }));

  const total = Number(scenario.ebitda.ebitda);
  if (steps.length === 0 || !Number.isFinite(total) || total <= 0) return null;

  const ceiling = total * 1.08;
  const plot = VIEW_H - PAD_TOP - PAD_BOTTOM;
  const y = (value: number) => PAD_TOP + plot - (value / ceiling) * plot;

  // One extra band for the closing column.
  const band = (VIEW_W - PAD_LEFT - PAD_RIGHT) / (steps.length + 1);
  const barW = Math.min(64, band * 0.56);

  let running = 0;
  const columns = steps.map((step, index) => {
    const from = running;
    running += step.amount;
    const centre = PAD_LEFT + band * (index + 0.5);
    return { ...step, from, to: running, centre };
  });

  const closing = PAD_LEFT + band * (steps.length + 0.5);

  // Labels are set at 12.5px, which runs at roughly 6.4px a character, and a
  // label may use its whole band because the one beside it is doing the same.
  const perLine = Math.max(8, Math.floor((band - 6) / 6.4));
  const nameLines = Math.max(
    ...columns.map((column) => wrap(itemLabel(column.item), perLine).length),
  );
  const tonesPresent = Array.from(new Set(columns.map((c) => c.tone)));

  return (
    <section className="panel bridge">
      <div className="panel-head">
        <div>
          <h2>What the agreement adds back</h2>
          <p>
            Every rise is one clause of the EBITDA definition exercising a permission the
            agreement grants. The closing column is the covenant EBITDA every scenario and
            every covenant on this deal is then measured from.
          </p>
        </div>
        <div className="small muted">
          {money(scenario.ebitda.base)} reported, {money(scenario.ebitda.ebitda)} after add-backs
        </div>
      </div>

      <div className="panel-body flush">
        <div className="bridge-canvas">
          <svg viewBox={`0 0 ${VIEW_W} ${VIEW_H}`} role="img"
            aria-label={
              "Waterfall from " +
              itemLabel(steps[0].item) +
              " to covenant EBITDA of " +
              exact(scenario.ebitda.ebitda)
            }
          >
            <defs>
              <pattern id="bridge-hatch" width="6" height="6" patternTransform="rotate(45)"
                patternUnits="userSpaceOnUse">
                <rect width="6" height="6" className="hatch-ground" />
                <line x1="0" y1="0" x2="0" y2="6" className="hatch-line" />
              </pattern>
            </defs>

            <line className="bridge-base" x1={PAD_LEFT} x2={VIEW_W - PAD_RIGHT}
              y1={y(0)} y2={y(0)} />

            {columns.map((column, index) => {
              const next = columns[index + 1];
              return (
                <g key={column.item} className={"bridge-col tone-" + column.tone}>
                  <rect
                    x={column.centre - barW / 2}
                    y={y(column.to)}
                    width={barW}
                    height={Math.max(1.5, y(column.from) - y(column.to))}
                    rx="1"
                  />
                  <line
                    className="bridge-link"
                    x1={column.centre + barW / 2}
                    x2={next ? next.centre - barW / 2 : closing - barW / 2}
                    y1={y(column.to)}
                    y2={y(column.to)}
                  />
                  <text className="bridge-value" x={column.centre} y={y(column.to) - 8}>
                    {money(column.display)}
                  </text>
                  <text className="bridge-name" x={column.centre} y={VIEW_H - PAD_BOTTOM + 20}>
                    {wrap(itemLabel(column.item), perLine).map((line, row) => (
                      <tspan key={line} x={column.centre} dy={row === 0 ? 0 : 14}>
                        {line}
                      </tspan>
                    ))}
                  </text>
                  {column.clause ? (
                    <text
                      className="bridge-clause"
                      x={column.centre}
                      y={VIEW_H - PAD_BOTTOM + 22 + nameLines * 14}
                    >
                      {column.clause}
                    </text>
                  ) : null}
                </g>
              );
            })}

            <g className="bridge-col tone-total">
              <rect x={closing - barW / 2} y={y(total)} width={barW}
                height={y(0) - y(total)} rx="1" />
              <text className="bridge-value" x={closing} y={y(total) - 8}>
                {money(scenario.ebitda.ebitda)}
              </text>
              <text className="bridge-name" x={closing} y={VIEW_H - PAD_BOTTOM + 20}>
                Covenant
              </text>
              <text
                className="bridge-clause"
                x={closing}
                y={VIEW_H - PAD_BOTTOM + 22 + nameLines * 14}
              >
                EBITDA
              </text>
            </g>
          </svg>
        </div>

        <div className="bridge-foot">
          <ul className="bridge-key">
            {tonesPresent.map((tone) => (
              <li key={tone} className={"tone-" + tone}>
                <i /> {TONE_NOTE[tone]}
              </li>
            ))}
          </ul>
          <button type="button" className="btn small secondary" onClick={() => onTrace(scenario)}>
            Show the working
          </button>
        </div>
      </div>
    </section>
  );
}
