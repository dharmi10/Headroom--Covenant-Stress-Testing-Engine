# The search for a second golden deal

**Outcome: no qualifying agreement was found, and no second deal was admitted.**

The brief was specific: admit one more agreement whose Consolidated EBITDA
definition **permits projected cost savings or synergies**, so that S0
(contractual) and S1 (without pro forma) differ and the ladder's first rung
stops being empty — with a maintenance covenant and only constructs the formula
language supports.

Seven agreements were read in full. Every one of them fails, and they fail for
the same three reasons. This file records the evidence so the gap in
`data/golden/` is explained rather than silent, and so the decision can be
disagreed with on the facts.

---

## What was searched

| Source | Query | Result |
| --- | --- | --- |
| The screened candidate list | `python -m scripts.screen_candidates` | Lantheus, Mercury Systems, Lifetime Brands, CACI located and read in full |
| EDGAR full-text search | `"reasonably identifiable and factually supportable"`, forms 8-K, 2023-01-01 to 2026-06-30 | 918 hits; the credit agreements among them sampled until the pattern was unambiguous |
| EDGAR full-text search | `"Covenant Adjusted EBITDA"`, forms 10-K/10-Q | 302 hits; United Parks & Resorts read because it is the rare filer that *publishes* a covenant-defined EBITDA |

## The three blockers

### 1. Every pro forma savings clause is time-limited

The formula language records time-limited savings as `unsupported` rather than
approximating them (`Headroom — PRD.md`, supported constructs; `README.md`).
The engine has no way to represent "only the portion of projected savings whose
underlying actions commenced within eighteen months counts" — it cannot filter a
value by the date of a business action. A formula that dropped the limit would
assert that *all* projected savings count up to the cap, which is not what any
of these contracts says.

Seven agreements, seven realisation windows, none absent:

| Borrower | Clause | The time limit, quoted |
| --- | --- | --- |
| Lantheus Holdings | (l) | "commenced within eighteen (18) months of such actions" |
| Mercury Systems | (vii) | "within eighteen (18) months after such merger or other business combination, acquisition or divestiture is consummated" |
| Lifetime Brands | (a)(xi) | "commenced within eighteen (18) months of such actions" |
| CACI International | (c) | "expected to be realized within twenty-four (24) months after the consummation of such Investment or asset disposition" |
| United Parks & Resorts | (disclosure) | "annualized estimated savings expected to be realized over the following 24 month period" |
| Mondee Holdings | — | "within 12 month[s]" |
| Western Digital | — | "within 18 month[s]" |

This is standard market drafting, not a quirk of the sample. The realisation
window is the mechanism by which a pro forma add-back is kept from being
open-ended, so an agreement that permits projected savings *without* one is not
a thing a lender would sign.

### 2. Three of the caps are not expressible either

Independently of the time limit, the cap on the savings pool is in several cases
outside what `CapPool` can state. The language supports `fixed`, `percentage`
(measured before or after the pool) and `greater_of`. It does not support a
percentage **plus** an open-ended external allowance:

**Lantheus**, cap on clauses (k), (l) and (m) together:

> "shall not exceed (A) 20% of Consolidated EBITDA (calculated prior to giving
> effect to such add-backs or adjustments) for such four-quarter period, **plus
> (B)** … the amount of any such cost savings … that would be permitted to be
> included in financial statements prepared in accordance with Regulation S-X
> under the Securities Act during such four-quarter period."

**Lifetime Brands**, clause (a)(xi) proviso (5):

> "shall not exceed 15% of EBITDA for such period (calculated without giving
> effect to clauses (a)(vi) and (a)(x) and this clause (a)(xi)) **plus** the
> amount of any such cost savings … permitted to be included in financial
> statements prepared in accordance with Regulation S-X under the Securities
> Act during such period."

The Regulation S-X tail is unbounded as far as the filings go: it is whatever a
pro forma statement would have been allowed to show. Expressing the cap as a
bare 20% or 15% would **understate what the contract permits**, which is the
wrong direction for a tool whose job is to say what the agreement allows.

**Mercury Systems**, clause (vii), caps the pool jointly with a different
section of the agreement:

> "when added to the aggregate amount of add backs made pursuant to Section
> 1.07(c), shall not exceed 25% of Consolidated EBITDA (after giving effect to
> this clause (vii), Section 1.07(c) and other pro forma adjustments)"

A pool spanning clauses in two places, with a basis that includes "other pro
forma adjustments", is not a pool the schema can describe.

### 3. The add-back value does not exist in public filings

This is the decisive blocker, and it is a fact about data rather than a
judgement about contract language.

`run_rate_cost_savings` is in `ANALYST_ONLY_ITEMS`
(`backend/evaluator/vocabulary.py`): projected savings appear in no XBRL
concept, because they are not a reported transaction. The amount actually added
back under the clause is certified in the quarterly **Compliance Certificate**,
which is not a public filing. CACI's clause says so in terms — the figure is
"as certified by the Borrower in the Compliance Certificate delivered by the
Borrower for such period."

So even if blockers 1 and 2 were set aside, S0 and S1 would still not differ.
With no sourced analyst value, S0 reports `missing_analyst_input` and the
covenant is `NOT_COMPUTABLE` — both scenarios decline together, and the rung is
empty for a new reason instead of the old one. None of the four screened filers
discloses a savings figure at all.

The one filer found that publishes anything comparable is **United Parks &
Resorts**, which reconciles to "Covenant Adjusted EBITDA as defined in the Debt
Agreements … including estimated cost savings". That figure is an aggregate
across several debt agreements under a composite definition, not the clause-level
amount for one four-quarter period. Mapping it onto a single clause of a single
agreement is exactly the unverified mapping Gate 2 exists to refuse.

## Why United Parks was not admitted despite disclosing its ratio

It was the strongest candidate on data and the weakest on contract structure.
Its maintenance covenant is **springing**:

> "The Revolving Credit Facility requires that the Company, **subject to a
> testing threshold**, comply on a quarterly basis with a maximum net first lien
> leverage ratio of 6.25 to 1.00. The testing threshold will be satisfied (and
> therefore the covenant must be complied with at the end of such quarter) if
> the aggregate amount of funded loans and issued letters of credit … exceeds an
> amount equal to 35% of the then-outstanding commitments under the Revolving
> Credit Facility."

A covenant that is only tested when the revolver is more than 35% drawn is
conditional on a fact the formula language has no way to state. Headroom would
print a verdict for a covenant that may not be in force that quarter, which is
worse than printing nothing. Its disclosed ratio is still used, for what it is
worth, in `docs/evaluation/disclosed-ratios.md`.

## Two further event-conditional thresholds

Both of the remaining two-covenant candidates also carry a threshold that moves
on an event rather than a date, which the `schedule` (a list of
`{from, threshold}` steps) cannot express:

- **CACI**: the borrower may *elect* a "Leverage Increase Period" after a
  Permitted Acquisition above $200,000,000, which "shall be automatically
  increased to 5.00:1.0" for four quarters, no more than twice in the term.
- **Mercury Systems**: "following the consummation of any Material Acquisition
  after the Covenant Relief Period End Date, the Consolidated Leverage Ratio set
  forth above shall increase to 5:00 to 1.00 for any Test Period ending after
  the consummation of such Material Acquisition and prior to the end of the
  fourth fiscal quarter end following such Material Acquisition."

Neither is a date-keyed step-down. Both would have to be recorded as
`unsupported` and the covenant tested against the base threshold with a
disclosure — defensible, but it adds a second approximation on top of the
savings clause.

## What was deliberately not done

- **The documented `unsupported` rule was not relaxed.** Admitting a
  time-limited savings clause as if it were unconditional would have made S0
  and S1 differ, which is the result the brief asked for. That is the reason
  not to do it: changing a correctness rule because it stands between the tool
  and a more interesting number is the definition of tuning.
- **No savings figure was estimated.** There is no filing to cite for one.
- **No deal was admitted on weaker evidence than Teleflex.** The standard is
  that the hand-written formula, the standard-library verifier and the hand
  calculation agree exactly. Nothing here got far enough to test that.

## What a qualifying deal would look like

For the record, so the search can be resumed:

1. A maintenance covenant tested unconditionally every quarter, with
   date-keyed thresholds only.
2. A projected-savings clause capped by a plain percentage, fixed amount or
   `greater_of`, with no Regulation S-X tail and no cross-section pool.
3. Either a time limit the reviewer is content to record as a disclosure rather
   than a blocker, or — better — a borrower that publishes the clause-level
   add-back, which in practice means a filer that voluntarily reproduces its
   Compliance Certificate.

Condition 3 is the hard one. On the evidence here it may require a private-credit
borrower rather than a public filer, which is outside what Headroom can source.

## Consequences recorded elsewhere

- `docs/evaluation/compiler.md` — the compiler measurement therefore has a
  sample of **one agreement**, not two. The dataset size is stated with the
  figure.
- `README.md` — the limitation "one agreement in the golden set" stands, with
  this file as the reason.
