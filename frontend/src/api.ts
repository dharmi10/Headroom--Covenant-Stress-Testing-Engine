/* The backend is the only thing the browser talks to.
 *
 * data.sec.gov sends no CORS headers, so every EDGAR fetch happens server
 * side; this module is a thin typed wrapper over the Python API and holds no
 * covenant logic of its own. Every number it carries is already a string,
 * because the backend computes in exact decimals and a JSON number would
 * quietly turn 4.75 into a float.
 */

import { isOffline, recordedResponse } from "./demo/offline";

const BASE = import.meta.env.VITE_API_BASE ?? "/api";

export type Verdict = "PASS" | "TIGHT" | "BREACH" | "NOT_COMPUTABLE";

export interface Span {
  start: number;
  end: number;
  quote: string;
}

export interface Review {
  decision: "accepted" | "edited" | "rejected" | "excluded_unsupported";
  note: string | null;
  reviewer: string | null;
  reviewed_at: string | null;
}

export interface Component {
  item: string;
  sign: "+" | "-";
  category: string;
  cap_pool: string | null;
  clause: string | null;
  reason: string | null;
  span: Span;
  review: Review | null;
}

export interface CapPool {
  kind: string;
  fixed_amount: string | null;
  pct: string | null;
  basis: string | null;
  label: string | null;
  span: Span | null;
}

export interface ScheduleStep {
  from: string;
  threshold: string;
}

export interface CovenantSpec {
  id: string;
  name: string | null;
  type: "max_ratio" | "min_ratio";
  numerator: unknown;
  denominator: unknown;
  schedule: ScheduleStep[];
  span: Span;
  reason: string | null;
  review: Review | null;
}

export interface DefinitionNode {
  term: string;
  depth: number;
  span: Span | null;
  resolved: boolean;
  references: string[];
}

export interface FormulaVersion {
  deal_id: string;
  version: number;
  status: "draft" | "approved" | "superseded";
  source_hash: string;
  approved_by: string | null;
  approved_at: string | null;
  ebitda: {
    formula_id: string;
    version: number;
    status: string;
    source_hash: string;
    drafted_with: {
      model: string;
      prompt_version: string;
      attempts: number;
    } | null;
    base: { item: string; clause: string | null; span: Span; reason: string | null };
    components: Component[];
    cap_pools: Record<string, CapPool>;
  };
  covenants: CovenantSpec[];
  definitions: Record<string, DefinitionNode>;
}

export interface Blocker {
  code: string;
  target: string;
  detail: string;
}

export interface DealStatus {
  deal_id: string;
  borrower: string;
  entity_name: string | null;
  cik: string;
  exhibit_url: string;
  source_hash: string;
  agreement_chars: number;
  latest_version: number | null;
  latest_status: string | null;
  approved_version: number | null;
  blockers: Blocker[];
  mapping_coverage: { verified: number; required: number } | null;
}

export interface DealSummary {
  deal_id: string;
  borrower: string;
  entity_name: string | null;
  cik: string;
  created_at: string;
}

export interface MappingRecord {
  formula_item: string;
  concept: string | null;
  status: "review_required" | "verified" | "unavailable";
  period_type: "duration" | "instant";
  rationale: string | null;
  mapping_version: number;
  analyst_value: string | null;
  analyst_value_as_of: string | null;
  decided_by: string | null;
  decided_at: string | null;
  candidates: { concept: string; reported: boolean }[];
}

export interface Reason {
  code: string;
  item: string | null;
  detail: string | null;
}

export interface FactRef {
  concept: string;
  value: string;
  unit: string;
  period_type: string;
  start: string | null;
  end: string | null;
  instant: string | null;
  form: string | null;
  accession: string | null;
  filed: string | null;
  origin: string;
  transformation: string | null;
  basis: string | null;
}

export interface ItemInput {
  item: string;
  value: string | null;
  reason: string | null;
  origin: string | null;
  concept: string | null;
  mapping_version: number | null;
  facts: FactRef[];
  note: string | null;
}

export interface PoolTrace {
  pool: string;
  kind: string;
  basis: string | null;
  e_before_pool: string;
  a_requested: string;
  cap: string;
  allowed: string;
  binding: boolean;
  attribution: { component: string; item: string; requested: string; allowed: string }[];
}

export interface ComponentLine {
  component: string;
  item: string;
  sign: string;
  /** What the contract calls the clause. */
  category: string;
  /** What it is judged as, once the filings have been consulted. Equal to
   * `category` except where a "one-time" charge was found to recur. */
  effective_category: string;
  recurrence_evidence: string | null;
  cap_pool: string | null;
  clause: string | null;
  requested: string | null;
  contribution: string | null;
  state: string;
  detail: string | null;
}

/** One item's recurrence test, with the years behind it. */
export interface RecurrenceFinding {
  item: string;
  concept: string | null;
  recurs: boolean;
  min_years: number;
  window_years: number;
  years_examined: number;
  years_reported: number;
  evidence: string;
  years: {
    fiscal_year_end: string;
    value: string;
    reported: boolean;
    accession: string | null;
    form: string | null;
  }[];
  note: string;
}

export interface SideTrace {
  value: string | null;
  gross: string | null;
  cash_netted: string | null;
  cash_available: string | null;
  cash_cap: string | null;
  parts: { item: string; value: string }[];
  reasons: Reason[];
}

export interface CovenantResult {
  covenant_id: string;
  covenant_name: string | null;
  covenant_type: string;
  scenario: string;
  threshold: string | null;
  ebitda: string | null;
  ratio: string | null;
  ratio_display: string | null;
  cushion: string | null;
  cushion_display: string | null;
  headroom_ebitda: string | null;
  debt_capacity: string | null;
  verdict: Verdict;
  side: SideTrace;
  reasons: Reason[];
  disclosures: Reason[];
}

export interface ScenarioResult {
  id: string;
  label: string;
  question: string;
  ebitda: {
    scenario: string;
    label: string;
    ebitda: string | null;
    base: string | null;
    e_outside_pools: string | null;
    pools: PoolTrace[];
    components: ComponentLine[];
    reasons: Reason[];
    disclosures: Reason[];
  };
  covenants: CovenantResult[];
}

export interface StepAttribution {
  from: string;
  to: string;
  delta: string | null;
  contributions: { component: string; item: string; delta: string }[];
}

/* The investment-risk panel. Presentation over figures the run already holds:
 * the backend computes it so the screens, the README and the tests all read
 * one implementation. It is deliberately outside the output hash, because a
 * reworded sentence is not a different measurement. */
export interface ScenarioDistance {
  scenario: string;
  label: string;
  ebitda: string | null;
  ratio: string | null;
  ratio_display: string | null;
  cushion: string | null;
  headroom_ebitda: string | null;
  decline_to_breach: string | null;
  decline_to_breach_display: string | null;
  verdict: Verdict;
}

export interface CovenantRisk {
  covenant_id: string;
  covenant_name: string | null;
  covenant_type: string;
  threshold: string | null;
  contractual_ratio: string | null;
  contractual_ratio_display: string | null;
  conservative_ratio: string | null;
  conservative_ratio_display: string | null;
  contractual_verdict: Verdict;
  conservative_verdict: Verdict;
  distances: ScenarioDistance[];
}

export interface RiskDriver {
  component: string;
  item: string;
  clause: string | null;
  delta: string;
}

export interface RiskSummary {
  deal_id: string;
  test_date: string;
  aggressive_dependence: string | null;
  aggressive_dependence_display: string | null;
  accepted_non_cash_share: string | null;
  accepted_non_cash_share_display: string | null;
  covenants: CovenantRisk[];
  drivers: RiskDriver[];
  prompt: string;
  prompt_code: string;
}

/* The hypothetical operating stress. Deliberately a separate shape from
 * ScenarioResult: it is a sensitivity on a finished run, not a fifth rung, and
 * the screen must not be able to render it as one. */
export interface StressPoint {
  decline: string;
  decline_display: string;
  ebitda: string | null;
  ratio: string | null;
  ratio_display: string | null;
  cushion: string | null;
  cushion_display: string | null;
  headroom_ebitda: string | null;
  debt_capacity: string | null;
  verdict: Verdict;
}

export interface StressedCovenant {
  scenario: string;
  scenario_label: string;
  covenant_id: string;
  covenant_name: string | null;
  covenant_type: string;
  threshold: string | null;
  base_ebitda: string | null;
  base_ratio: string | null;
  base_ratio_display: string | null;
  base_cushion: string | null;
  base_verdict: Verdict;
  breakeven_decline: string | null;
  breakeven_decline_display: string | null;
  points: StressPoint[];
}

export interface OperatingStress {
  deal_id: string;
  test_date: string;
  declines: string[];
  declines_display: string[];
  caveat: string;
  covenants: StressedCovenant[];
}

export interface RunResult {
  deal_id: string;
  test_date: string;
  formula_version: number;
  source_hash: string;
  evaluator_version: string;
  tight_band: string;
  headline_verdict: Verdict;
  reporting_basis: string | null;
  reporting_basis_note: string | null;
  aggressive_dependence: string | null;
  aggressive_dependence_display: string | null;
  accepted_non_cash_share: string | null;
  accepted_non_cash_share_display: string | null;
  arguably_accepted_items: string[];
  recurrence: RecurrenceFinding[];
  scenarios: ScenarioResult[];
  steps: StepAttribution[];
  inputs: {
    deal_id: string;
    test_date: string;
    quarters: string[];
    basis: string | null;
    basis_note: string | null;
    items: Record<string, ItemInput>;
  };
  mapping_versions: Record<string, number>;
  reasons: Reason[];
  output_hash: string;
  risk_summary?: RiskSummary;
  operating_stress?: OperatingStress;
}

export interface StoredRun {
  run_id: number;
  test_date: string;
  formula_version: number;
  evaluator_version: string;
  output_hash: string;
  superseded: boolean;
  headline_verdict: Verdict | null;
  created_at: string;
}

/** Which clause the backend is asking the analyst to paste. */
export type PasteSection = "ebitda_definition" | "financial_covenants";

export interface ClauseRequest {
  section: PasteSection;
  /** The compile field that answers it. */
  paste_field: "ebitda_clause" | "covenant_clause";
}

export class ApiError extends Error {
  readonly status: number;
  readonly blockers: Blocker[];
  /** Set when the agreement's layout defeated the locators and a human has to
   *  paste the clause. Carries which clause, so the screen can ask for it. */
  readonly clause: ClauseRequest | null;

  constructor(
    status: number,
    message: string,
    blockers: Blocker[] = [],
    clause: ClauseRequest | null = null,
  ) {
    super(message);
    this.status = status;
    this.blockers = blockers;
    this.clause = clause;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const readOnly = (init?.method ?? "GET").toUpperCase() === "GET";

  // If the backend is already known to be unreachable, do not keep waiting on
  // it: answer reads from the recording straight away.
  if (readOnly && isOffline()) {
    const recorded = recordedResponse<T>(path);
    if (recorded !== undefined) return recorded;
  }

  let response: Response;
  try {
    response = await fetch(BASE + path, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch (exc) {
    // The API did not answer at all. A read can be served from the recorded
    // golden deal; a write cannot, and says so rather than pretending.
    if (readOnly) {
      const recorded = recordedResponse<T>(path);
      if (recorded !== undefined) return recorded;
    }
    throw new ApiError(
      0,
      "The engine is not answering on " +
        BASE +
        ". Start it with `make api`, or reload to browse the recorded golden deal.",
    );
  }
  if (!response.ok) {
    let message = response.status + " " + response.statusText;
    let blockers: Blocker[] = [];
    let clause: ClauseRequest | null = null;
    try {
      const body = await response.json();
      const detail = body?.detail;
      if (typeof detail === "string") {
        message = detail;
      } else if (detail && typeof detail === "object") {
        message = detail.message ?? message;
        blockers = detail.blockers ?? [];
        if (detail.section && detail.paste_field) {
          clause = { section: detail.section, paste_field: detail.paste_field };
        }
      } else if (Array.isArray(body?.detail)) {
        message = body.detail.map((d: { msg?: string }) => d.msg).join("; ");
      }
    } catch {
      /* the body was not JSON; the status line is all we have */
    }
    if (readOnly && response.status >= 500) {
      const recorded = recordedResponse<T>(path);
      if (recorded !== undefined) return recorded;
    }
    throw new ApiError(response.status, message, blockers, clause);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  deals: () => request<DealSummary[]>("/deals"),

  deal: (id: string) => request<DealStatus>("/deals/" + id),

  createDeal: (body: {
    deal_id: string;
    borrower: string;
    cik: string;
    exhibit_url: string;
  }) => request<DealStatus>("/deals", { method: "POST", body: JSON.stringify(body) }),

  agreement: (id: string, start: number, end: number) =>
    request<{ start: number; end: number; total: number; text: string }>(
      "/deals/" + id + "/agreement?start=" + start + "&end=" + end,
    ),

  versions: (id: string) =>
    request<{ version: number; status: string; created_at: string; source_hash: string }[]>(
      "/deals/" + id + "/formula",
    ),

  version: (id: string, version: number) =>
    request<{
      version: number;
      status: string;
      formula: FormulaVersion;
      compile_log: { calls: unknown[] } | null;
      blockers: Blocker[];
    }>("/deals/" + id + "/formula/" + version),

  /** Draft the formula. The two clauses are the analyst's fallback for a
   *  layout the locators cannot read; both are pasted from the agreement. */
  compile: (id: string, clauses?: { ebitda_clause?: string; covenant_clause?: string }) =>
    request<{ version: number; status: string; formula: FormulaVersion; blockers: Blocker[] }>(
      "/deals/" + id + "/compile",
      { method: "POST", body: JSON.stringify(clauses ?? {}) },
    ),

  review: (
    id: string,
    version: number,
    body: {
      reviewer: string;
      decisions: {
        target: string;
        decision: string;
        note?: string | null;
        item?: string | null;
        sign?: string | null;
        category?: string | null;
        cap_pool?: string | null;
      }[];
    },
  ) =>
    request<{ version: number; formula: FormulaVersion; blockers: Blocker[] }>(
      "/deals/" + id + "/formula/" + version + "/review",
      { method: "POST", body: JSON.stringify(body) },
    ),

  approve: (id: string, version: number, reviewer: string) =>
    request<{ version: number; status: string }>(
      "/deals/" + id + "/formula/" + version + "/approve",
      { method: "POST", body: JSON.stringify({ reviewer }) },
    ),

  newDraft: (id: string, version: number) =>
    request<{ version: number; status: string }>(
      "/deals/" + id + "/formula/" + version + "/new-draft",
      { method: "POST" },
    ),

  mappings: (id: string) =>
    request<{ deal_id: string; formula_version: number; records: MappingRecord[] }>(
      "/deals/" + id + "/mappings",
    ),

  decideMapping: (
    id: string,
    item: string,
    body: {
      status: string;
      rationale: string;
      concept?: string | null;
      analyst_value?: string | null;
      analyst_value_as_of?: string | null;
      reviewer?: string | null;
    },
  ) =>
    request<MappingRecord>("/deals/" + id + "/mappings/" + item, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  testDates: (id: string) =>
    request<{ test_dates: string[] }>("/deals/" + id + "/test-dates"),

  runs: (id: string) => request<StoredRun[]>("/deals/" + id + "/runs"),

  run: (id: string, runId: number) =>
    request<{ run_id: number; superseded: boolean; result: RunResult }>(
      "/deals/" + id + "/runs/" + runId,
    ),

  createRun: (id: string, testDate: string) =>
    request<{ run_id: number; output_hash: string; result: RunResult }>(
      "/deals/" + id + "/runs",
      { method: "POST", body: JSON.stringify({ test_date: testDate }) },
    ),
};
