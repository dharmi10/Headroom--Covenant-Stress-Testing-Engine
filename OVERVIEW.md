# Headroom — end-to-end project overview

A single document covering what this project is, why it exists, who it is for,
how it works, what it is built with, and what it deliberately refuses to do.

- **Name:** Headroom — Covenant Stress Testing Engine
- **One line:** a covenant sensitivity engine for private credit that uses an
  LLM only to draft a typed formula from contract text, behind human approval
  and an auditable, deterministic calculation.
- **Status:** one real credit agreement running end to end, every figure
  hand-verified by two independent implementations. 219 tests.
- **Branch at time of writing:** `improve/generalise-and-measure`
- **Source of record for intent:** `Headroom — PRD.md`; for departures from it,
  `docs/decisions.md`.

---

## Contents

1. [What it is](#1-what-it-is)
2. [Why it was built](#2-why-it-was-built)
3. [Who it is for](#3-who-it-is-for)
4. [The finance in seven terms](#4-the-finance-in-seven-terms)
5. [How it works: the two loops](#5-how-it-works-the-two-loops)
6. [The compile loop in detail](#6-the-compile-loop-in-detail)
7. [The formula language](#7-the-formula-language)
8. [The two approval gates](#8-the-two-approval-gates)
9. [The evaluate loop in detail](#9-the-evaluate-loop-in-detail)
10. [The scenario ladder](#10-the-scenario-ladder)
11. [The cap engine](#11-the-cap-engine)
12. [Covenant maths and verdicts](#12-covenant-maths-and-verdicts)
13. [Failing closed](#13-failing-closed)
14. [One basis per window](#14-one-basis-per-window)
15. [Recurrence detection](#15-recurrence-detection)
16. [Tech stack, with reasons](#16-tech-stack-with-reasons)
17. [Repository layout](#17-repository-layout)
18. [Data model and API surface](#18-data-model-and-api-surface)
19. [The frontend](#19-the-frontend)
20. [Running it](#20-running-it)
21. [How it is kept honest: tests and metrics](#21-how-it-is-kept-honest-tests-and-metrics)
22. [What it found on the golden deal](#22-what-it-found-on-the-golden-deal)
23. [Known limitations and what it does not claim](#23-known-limitations-and-what-it-does-not-claim)
24. [What would come next](#24-what-would-come-next)

---

## 1. What it is

Headroom takes a real credit agreement filed with the SEC and the borrower's
public XBRL financials, and answers one question a lender cares about:

> **How much of this borrower's covenant cushion is real, and how much of it is
> made of add-backs the agreement happens to permit?**

It does that by turning the agreement's own definition of *Consolidated EBITDA*
into an executable, versioned formula, then recalculating every financial
covenant four times — once on the contract's terms, and three times with
successively more of the aggressive adjustments stripped out.

The output is not a single number. It is a verdict per covenant per scenario
(PASS / TIGHT / BREACH / NOT_COMPUTABLE), the leverage and coverage ratios, the
cushion, the additional debt capacity, an attribution of *which clause* caused
each fall between scenarios, and a canonical hash over the whole result so two
runs can be compared for identity.

An LLM is used for exactly one thing: drafting the typed formula from clause
text. After a human approves that formula and the data mappings, nothing in the
calculation touches a model.

---

## 2. Why it was built

**The problem.** Private credit loans carry maintenance covenants such as
"Consolidated Total Net Debt must not exceed 4.50x Consolidated EBITDA, tested
quarterly." But every agreement defines its own Consolidated EBITDA: GAAP
earnings plus a negotiated list of add-backs — restructuring charges, stock
compensation, impairment, and in looser deals, *projected* cost savings the
borrower has not yet earned.

Loose add-backs inflate the denominator of the leverage test. The consequence
is that a covenant can look comfortable while the cushion rests almost entirely
on adjustments:

> Net income 40 + interest 25 + tax 10 + D&A 25 = EBITDA 100. Debt is 450
> against a 5.00x limit, so the covenant needs EBITDA ≥ 90 and the cushion is
> 10%. Now add back 15 of restructuring: EBITDA is 115 and the cushion is about
> 22%. **The covenant looks twice as safe and the business has not changed at
> all.**

Research from the St. Louis Fed links add-back intensity to higher default
risk, so this is not a cosmetic concern.

**What already exists.** Commercial tools (Hebbia, V7, Lumonic, Ontra) extract
covenant terms from agreements. They stop at extraction — you get the clause
back as text or as fields in a table.

**The gap Headroom fills.** Extraction is not a calculation. Headroom turns the
definition into an *executable* formula, versions it immutably, and measures how
much of the cushion depends on each class of adjustment. The interesting
artefact is not "here is what clause (b)(x) says" but "strip clause (b)(x) and
leverage moves from 1.84x to 1.86x, and here is the arithmetic."

**Why the architecture looks the way it does.** Finance needs reproducible,
auditable numbers. An LLM that computes a covenant ratio is unauditable and
non-reproducible, so the model is confined to a transcription job — clause text
in, typed formula out, every citation verified against the source — and a human
signs off before any number is produced.

---

## 3. Who it is for

**Primary user: a credit analyst on a private-credit portfolio-monitoring
team.** Someone who holds a book of loans, has to confirm quarterly that each
borrower is in compliance, and has to form a view on how fragile that compliance
is. The flow is shaped around that job:

| They need to | Headroom gives them |
| --- | --- |
| Know whether the borrower passes | Verdict, ratio, cushion, debt capacity per covenant |
| Know whether passing *means* anything | The same figures under three progressively stricter EBITDA definitions |
| Defend the number to an IC or a credit committee | Every figure traced to a clause offset or an SEC accession number |
| Do it again next quarter cheaply | Re-run steps 6–7 only; the formula and mappings are already approved |
| Not be lied to by the tool | Missing inputs come back as reason codes, never as zeros |

**Secondary audiences:** a credit committee or IC reading the audit trail; a
reviewer auditing the analyst's work (the output hash and version pins make this
mechanical); and anyone evaluating the engineering — the project is explicitly
built so that *how it is kept honest* is as inspectable as the result.

**Not for:** retail investors, borrowers producing their own official compliance
certificates, or anyone wanting a chat interface over a contract.

---

## 4. The finance in seven terms

| Term | Meaning | Example |
| --- | --- | --- |
| **EBITDA** | Earnings before interest, taxes, depreciation and amortisation — a proxy for cash generation | 40 + 25 + 10 + 25 = 100 |
| **Add-back** | An item the agreement lets the borrower add to EBITDA, usually "one-time" or "non-cash" | Restructuring 15, stock comp 8 |
| **Maintenance covenant** | A ratio the borrower must satisfy every quarter or be in default | Total leverage ≤ 4.50x |
| **Leverage ratio** | Debt ÷ EBITDA; higher is riskier | 450 ÷ 100 = 4.50x |
| **Interest coverage** | EBITDA ÷ interest expense; lower is riskier | 100 ÷ 25 = 4.0x |
| **Headroom (cushion)** | How far EBITDA can fall before the covenant breaks | Debt 450 at 5.00x needs EBITDA ≥ 90 → cushion 10% |
| **TTM** | Trailing twelve months: covenants are tested on the last four quarters combined | Q3 2024 + Q4 + Q1 2025 + Q2 2025 |

---

## 5. How it works: the two loops

Headroom is two loops that meet at exactly one object: an **approved formula
version**.

```mermaid
flowchart LR
    A["Credit agreement<br/>EDGAR exhibit"] --> B["Typed formula<br/>drafted, then approved"]
    C["XBRL financials<br/>companyfacts"] --> D["TTM inputs<br/>mapped, then approved"]
    B --> E["Four scenarios<br/>recalculated from scratch"]
    D --> E
    E --> F["Verdict, cushion, debt capacity<br/>and a canonical output hash"]
```

**The compile loop runs once per agreement.** It fetches the exhibit, normalises
it to one text with stable character offsets, locates the definitions and the
covenant section with regular expressions, resolves cross-referenced defined
terms, makes one LLM call per target to draft the typed formula, and verifies
every cited span against the source text. It ends at a human-approved immutable
version.

**The evaluate loop runs every test quarter and never touches the LLM.** It
fetches `companyfacts`, picks one reporting basis for the whole run, builds each
trailing-twelve-month window from exactly four contiguous quarters, resolves
each formula item through its approved mapping, recalculates S0–S3 from the base
term up, evaluates cap pools inside each scenario, and decides each covenant by
exact cross-multiplication.

That split is the whole design. The expensive, non-deterministic, human-reviewed
work happens once. The quarterly work is pure arithmetic over versioned inputs,
which is why a rerun is cheap, repeatable, and checkable by a third party.

```mermaid
flowchart TB
    subgraph compile["COMPILE — once per agreement"]
        direction TB
        A1["Fetch the exhibit from EDGAR"]
        A2["Normalise to one text with stable offsets, hash it"]
        A3["Locate definitions and covenants<br/>regex, no LLM"]
        A4["Resolve referenced terms to depth 2"]
        A5["Draft the typed formula<br/>the one LLM call, one retry"]
        A6["Verify every span against the agreement text"]
        A1 --> A2 --> A3 --> A4 --> A5 --> A6
    end

    subgraph evaluate["EVALUATE — every test quarter"]
        direction TB
        B1["Fetch companyfacts"]
        B2["Choose one reporting basis for the whole run"]
        B3["Build each TTM window<br/>four contiguous quarters, exactly"]
        B4["Resolve every item through its mapping"]
        B5["Recalculate S0 to S3 from scratch"]
        B6["Evaluate cap pools inside each scenario"]
        B7["Test each covenant by cross-multiplication"]
        B1 --> B2 --> B3 --> B4 --> B5 --> B6 --> B7
    end

    A6 --> G1{{"GATE 1<br/>a human reviews every component<br/>against its clause"}}
    G1 --> V[["Immutable formula version"]]
    G2{{"GATE 2<br/>a human verifies every data mapping<br/>with a written rationale"}} --> B4
    V --> B5
    B7 --> OUT[["Canonical output hash"]]
```

### The analyst's flow, step by step

1. **Add a deal** — enter the borrower's CIK and the EDGAR URL of the credit
   agreement exhibit.
2. **Locate** — Headroom fetches the agreement, finds the definitions article
   and the financial covenant section, and builds the definitions graph. No LLM.
3. **Draft** — the LLM drafts the Consolidated EBITDA formula and each financial
   covenant. Every component cites an exact span; anything the language cannot
   express is marked `unsupported` rather than approximated.
4. **Approve the formula (Gate 1)** — each component is shown beside its
   highlighted clause with its sign, category and cap rule. Accept, edit, reject,
   or exclude-as-unsupported with a note. Approval freezes an immutable version.
5. **Approve the mappings (Gate 2)** — each formula item gets a proposed XBRL
   concept at status `review_required`; the analyst marks it `verified` with a
   written rationale, or `unavailable`.
6. **Run** — for a chosen test quarter, build TTM financials and recalculate
   every covenant under all four scenarios independently.
7. **Read** — deal overview, then the stress view, then the audit trail for any
   number.

Next quarter: steps 6 and 7 only. Editing an approved formula or mapping starts
a *new* version, and runs built on the old one are marked `superseded` rather
than deleted.

---

## 6. The compile loop in detail

**Fetch** (`backend/agreement/fetch.py`, `backend/edgar/client.py`). An HTTP
client with a descriptive `User-Agent`, an 8 req/s throttle (the SEC publishes
10/s), a host allowlist of `www.sec.gov`, `data.sec.gov`, `efts.sec.gov`, and an
on-disk cache keyed by URL. `data.sec.gov` sends no CORS headers, so every fetch
is server-side; the cache means a quarterly rerun touches the network once and
then reproduces offline.

**Normalise** (`backend/agreement/normalise.py`). Every span in a formula is a
character offset into the text this module produces, so normalisation must be
deterministic and must be the only normalisation in the system. Two rules do the
work: inline tags are removed without inserting anything (filers wrap single
words in `<font>` tags, and adding a space there would split words), and
block-level tags become a single newline (without one, the last word of a
paragraph joins the first word of the next). The source hash is taken over the
*normalised* text, so a reformatted-but-identical filing does not invalidate an
approved formula.

It also maps the C1 control block (U+0085, U+0091–U+0097) to the cp1252
punctuation it stands for. One real filing contained U+0093 some 636 times where
left double quotes belong — and since every defined term in a credit agreement is
announced by a quotation mark, the locator saw *zero* definitions in a 555,339
character agreement until this was fixed.

**Locate** (`backend/agreement/locate.py`). Finding sections is a parsing
problem, not a reasoning problem: the document announces its own structure in
headings and in the `"Term" means` pattern. Doing it with regular expressions is
free, instant, and traceable to a character offset — and it means the LLM is sent
only the few thousand characters that matter rather than a 150-page agreement.
When a layout defeats the patterns, the fallback is a human pasting the clause,
never a second model call. The paste is a pointer rather than a source: it is
matched back into the stored agreement ignoring only whitespace, and the
compiler is given the agreement's own text at the agreement's own offsets, so
the spans drafted from it verify like any other. A paste that is not in this
agreement, or that appears in it twice, is refused rather than placed at a best
guess (`locate_pasted` in `backend/agreement/locate.py`).

**Resolve** (`backend/agreement/definitions.py`). The EBITDA definition is
written in terms of other defined terms ("Consolidated Net Income"), and those in
terms of more. A deterministic graph resolves them to depth 2 and ships only
those definitions with the draft request. A term used but defined nowhere becomes
`unresolved_reference`, which blocks approval — correctly, because a formula built
on a term nobody can find is not reviewable.

**Draft** (`backend/compiler/draft.py`, `backend/compiler/prompt.py`). One call
per target: the EBITDA definition with its resolved references, then each
financial covenant. The model is given clause text with its real character
offsets and asked for a typed formula and nothing else. It is never asked to
compute anything and never asked what a number should be. At most one retry,
carrying the exact validation errors. Every draft records the model id, the
prompt version (`compile-v1`) and the attempt count in `drafted_with`, so a
formula approved last quarter still says what produced it.

> **On temperature.** The PRD specifies temperature 0. Current Claude models
> reject the sampling parameters outright, so the determinism Headroom needs is
> not bought from the sampler. It comes from the closed schema, span
> verification, the retry carrying validation errors, and human approval. A
> drafted formula is a proposal either way. (`docs/decisions.md`)

**Verify** (`backend/compiler/spans.py`). Every span is checked before any human
sees the draft: the agreement text at `[start:end]` must equal the quote after
whitespace normalisation, or the draft is rejected. This proves the cited text
*exists*. It does **not** prove the clause was read correctly — a real span
attached to the wrong item passes this check. That is what component-level review
and the separately measured semantic accuracy are for.

---

## 7. The formula language

A closed, typed JSON format validated by Pydantic v2 with `extra="forbid"` and
`strict=True`, so a field the LLM invents is a validation error rather than a
silent extra. It is deliberately small: anything it cannot express is recorded as
`unsupported` with its span and a reason, because an approximated covenant is
worse than an absent one.

### Closed item vocabulary (`backend/evaluator/vocabulary.py`)

| Group | Items |
| --- | --- |
| Base | `net_income` |
| Standard adjustments | `interest_expense`, `income_tax_expense`, `depreciation_amortization` |
| Discretionary adjustments | `stock_based_compensation`, `restructuring_charges`, `impairment_charges`, `transaction_costs`, `run_rate_cost_savings`, `other_non_cash_charges` |
| Deductions | `gain_on_asset_sales`, `other_non_cash_gains` |
| Debt and cash | `long_term_debt`, `current_portion_long_term_debt`, `short_term_borrowings`, `finance_lease_liabilities`, `cash_and_equivalents` |
| Sentinels | `unmapped` (a clause item outside the vocabulary), `unsupported` (a construct the language cannot express) |

Nothing outside these names can enter a formula. Both sentinels block approval
until a reviewer resolves them, which is what keeps the language *closed* rather
than merely suggestive.

Three further distinctions the vocabulary encodes: `INSTANT_ITEMS` (balances,
needing a fact dated at the test date, versus flows needing four quarters),
`ANALYST_ONLY_ITEMS` (`run_rate_cost_savings` — projected savings appear in no
XBRL concept, so only a sourced analyst value can supply one), and
`NON_NEGATIVE_FLOW_ITEMS` (`depreciation_amortization`, `interest_expense` — see
[§14](#14-one-basis-per-window)).

### Supported constructs

| Construct | Status | Example clause |
| --- | --- | --- |
| Base plus signed components | Supported | "plus, to the extent deducted… interest expense" |
| Fixed cap | Supported | "not to exceed $25,000,000" |
| Percentage cap measured *before* the pool | Supported | "15% of Consolidated EBITDA, calculated before such add-backs" |
| Percentage cap measured *after* the pool | Supported, one pool per formula | "calculated after giving effect to such add-backs" |
| `greater_of` fixed and percentage | Supported | "the greater of $50,000,000 and 15%…" |
| Shared pool across several items | Supported when the clause defines the pool | "the aggregate amount added back under clauses (f) and (g)" |
| Net debt with a cash cap | Supported | "less unrestricted cash not exceeding $75,000,000" |
| Step-down threshold schedule | Supported | "5.00x through 2025, 4.75x thereafter" |
| Nested caps, caps referencing caps, `lesser_of` chains | **Rejected as `unsupported`** | — |
| Time-limited savings, ratio-conditional items | **Rejected as `unsupported`** | — |

### Shape of the objects (`backend/evaluator/schema.py`)

- `Span` — `{start, end, quote}`; `end > start`, and the quote is what makes it
  checkable.
- `Component` — one signed line of the EBITDA definition: `item`, `sign`,
  `category`, optional `cap_pool`, `span`, `clause` label, optional `reason`,
  optional frozen `review`.
- `CapPool` — `kind` ∈ `fixed | percentage | greater_of`, plus `fixed_amount`,
  `pct` (strictly between 0 and 1) and `basis` ∈ `before_pool | after_pool`,
  validated for mutual consistency.
- `EbitdaFormula` — `base` term plus components plus pools. Validates that every
  referenced pool is defined, every defined pool is used, and at most one pool is
  measured `after_pool` (two would depend on each other).
- `Covenant` — `type` ∈ `max_ratio | min_ratio`, a `numerator` and `denominator`
  (one side is `consolidated_ebitda`, the other a list of items with optional
  `net_of_cash`), a date-ordered `schedule` of thresholds, and a `span`. A
  `max_ratio` must divide *by* EBITDA; a `min_ratio` must have EBITDA on top.
- `FormulaVersion` — the EBITDA formula, the covenants, and the definitions
  graph they were drafted against, with `status` ∈ `draft | approved |
  superseded`. Validates unique covenant ids, matching versions and source
  hashes, and that an approved version records who approved it and when.

Every money amount is an `Amount`: a `Decimal` accepted from a string or int,
serialised back to a string. **Floats are rejected at the schema boundary** — a
threshold of `4.75` has to compare exactly, and `0.1 + 0.2 != 0.3` is not an
acceptable property for a covenant test.

---

## 8. The two approval gates

Nothing computes until both gates are cleared, and neither can be bypassed by
reaching for a different API route — the rules live in the service layer
(`backend/api/service.py`), not in the routes.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> draft: compiled, or hand-written
    draft --> draft: reviewer edits or excludes a component
    draft --> approved: every blocker cleared
    approved --> superseded: a later version is approved
    note right of approved
        Immutable. Runs cite it by number, and
        runs built on an older version are marked
        superseded rather than deleted.
    end note
```

**Gate 1 — the formula.** Approval is refused while anything is unresolved
(`backend/evaluator/approval.py`): an item outside the vocabulary, a construct
the language cannot express, an unreviewed component or covenant, two components
resolving to the same item, two items mapped to the same reported concept, or a
referenced definition nobody can find. A reviewer decision of `edited`,
`rejected` or `excluded_unsupported` **requires a note** — enforced in the schema.

**Gate 2 — the data mappings** (`backend/edgar/mapping.py`). `backend/mapping.yaml`
lists candidate us-gaap concepts per formula item, but a candidate is only a
suggestion: an *available* concept is not necessarily the *contractual* item.
Interest expense scope is the classic trap. So each deal gets its own record per
item with a status:

| Status | Meaning |
| --- | --- |
| `review_required` | Proposed, not yet usable — a run reports `ambiguous_mapping` |
| `verified` | Approved with a written rationale; only these can compute |
| `unavailable` | No suitable concept; needs a sourced analyst value or stays not computable |

A mapping decision creates a new mapping *version*; runs record which versions
they used.

**One documented resolution between the two.** The PRD both lists
`unsupported_adjustment` as a NOT_COMPUTABLE reason *and* lets a reviewer unblock
approval by excluding an unsupported component. Both cannot hold, or the
exclusion would be pointless. Headroom's rule: an unresolved `unmapped` /
`unsupported` component blocks approval; a component the reviewer *excluded with
a note* is left out of the calculation and recorded as an
`unsupported_adjustment` **disclosure** on every scenario that would have
included it. The exclusion is never invisible — it just does not pretend the whole
run is unusable.

---

## 9. The evaluate loop in detail

**Facts with provenance** (`backend/edgar/facts.py`). One `companyfacts` call
returns everything a company has ever reported. This module turns the relevant
part into facts that remember where they came from: concept, value, unit, period
type with start/end or instant date, form, accession number, filing date, fiscal
year and period, and whether the value was `reported` or `derived` (with the
transformation recorded). Only periodic reports and their amendments count
(`10-K`, `10-Q`, `10-K/A`, `10-Q/A`, `10-KT`, `10-QT`) — a fact first seen in an
8-K or an S-1 is not part of the quarterly reporting series.

**TTM construction** (`backend/edgar/ttm.py`). Covenants are tested on the last
four quarters combined, so every duration item has to become a sum of **exactly
four contiguous quarters** ending on the test date, and every balance item has to
be a fact dated **exactly** at the test date. Nothing is interpolated, pro-rated
or defaulted to zero.

Two rules here came from the data rather than the spec, and both are recorded in
`docs/decisions.md`:

- **The compatibility key is concept, unit and start date — not fiscal year.**
  The `fy` field in `companyfacts` carries the fiscal year of *the report a fact
  appeared in*, not of the period it covers. Teleflex's nine-month 2025 fact
  carries `fy: 2025` while its six-month 2025 fact carries `fy: 2026`, because
  the latter was restated later. Keying on `fy` splits one year-to-date series in
  two and silently loses the quarter at the split — exactly the quarter the window
  needs. A year-to-date series starts on the first day of its fiscal year, so a
  shared start date identifies the fiscal year *from the data* rather than from a
  label.
- **Quarters are derived from any two year-to-date periods, not only Q4.** The
  PRD names `Q4 = FY − 9M YTD`; that is one case of a general rule. Filers
  routinely report depreciation, stock compensation and impairment year-to-date
  only, so Q2 and Q3 need the same subtraction. The compatibility check is
  identical, and a *reported* quarter always beats a *derived* one for the same
  period.

**The evaluator's input boundary** (`backend/evaluator/inputs.py`). The evaluator
never fetches anything. It is handed a resolved `PeriodInputs` where each item
either has an exact value with its provenance (`reported` / `derived` /
`analyst`) or a reason code explaining why it has none. That boundary is what
makes a run reproducible: the same inputs and the same formula version always
produce the same numbers.

**The run** (`backend/evaluator/run.py`, orchestrated by `backend/pipeline.py`).
A run is a pure function of an approved formula version and a resolved input set.
Nothing in it fetches, caches or guesses. It produces every covenant under every
scenario, the step attributions, the headline dependence figures, the full audit
trail, and a **canonical output hash** over sorted-key JSON with decimals as
strings.

---

## 10. The scenario ladder

The categories are the ones a credit professional argues about, not a neutral
description of where a charge sits in the accounts. (This was a deliberate
revision — see [§22](#22-what-it-found-on-the-golden-deal).)

| Category | What is in it |
| --- | --- |
| `standard` | Interest, taxes, depreciation and amortisation — the "ITDA" of EBITDA. Nobody disputes these. |
| `accepted_non_cash` | Impairment, amortisation of acquired intangibles, stock-based compensation. Normally allowed — though stock compensation is only *arguably* accepted, since it is a real cost of paying people, and the UI says so. |
| `one_time` | A charge the contract calls unusual or non-recurring **and which the filings do not show recurring**. |
| `aggressive_recurring` | A charge added back as "one-time" that the borrower has reported in most of the last four fiscal years. Decided from the filings, not from the clause. |
| `aggressive_pro_forma` | Projected cost savings, synergies, run-rate adjustments: money the borrower has not earned. |

Each scenario keeps fewer classes, and **every scenario is recalculated from the
base term up** — never by subtracting from the one before.

| Scenario | Label | Keeps | Answers |
| --- | --- | --- | --- |
| **S0** | Contractual | everything the agreement permits | What does the agreement permit? |
| **S1** | Without pro forma | all but projected savings | What if the projected savings never arrive? |
| **S2** | Without aggressive adjustments | all but pro forma and recurring "one-time" | What survives if every aggressive add-back is disallowed? |
| **S3** | Conservative EBITDA | `standard` and `accepted_non_cash` only | What does the business earn on terms a lender would accept? |

**Why recalculating matters.** If a pool capped at 20 holds restructuring of 15
and projected savings of 15, then S0 allows 20 and S1 allows the full 15 — not 5.
Subtracting the removed item from S0 would be wrong by 10. This is the single
most important reason the scenario engine is not a set of subtractions.

**The headline figures.** *Aggressive adjustment dependence* is `(S0 − S2) ÷ S0`.
The *accepted non-cash share* is reported **separately**, because it is a
different argument: a lender disputing a goodwill impairment add-back is making a
much weaker case than one disputing projected synergies. Collapsing the two into
one number is what made an earlier version of this project overstate its finding
thirtyfold.

Every step between neighbouring scenarios is attributed to the components that
caused it (`StepAttribution`), so the stress screen can say *which clause* cost
how much.

---

## 11. The cap engine

A cap pool is evaluated **inside each scenario** and never carried over from
another. For a pool, let `E` be the EBITDA contributed by every other component
included in that scenario, `A` the sum of the pool's included items, `F` a fixed
amount, `p` a percentage:

| Cap kind | Cap `C` |
| --- | --- |
| `fixed` | `F` |
| `percentage`, measured before pool | `p × E` |
| `percentage`, measured after pool | `p × E ÷ (1 − p)` |
| `greater_of` | `max(F, percentage cap)` |

The after-pool form solves `x ≤ p(E + x)` for `x`. The allowed amount is
`min(A, max(C, 0))`, so a negative `E` gives a percentage cap of **zero** rather
than a negative allowance. EBITDA is then `E + allowed`.

**What `E` means with several pools.** A `before_pool` percentage is measured
"prior to giving effect to all such add-backs", so its `E` excludes every pooled
allowance, not just its own. An `after_pool` percentage is measured on EBITDA
including its own pool, so its `E` *includes* the other pools' allowances. Two
after-pool pools would depend on each other, which the schema rejects as
unsupported; with at most one, evaluation order is fixed and the result is
independent of the order components happen to be listed in (a property proven by
a Hypothesis test).

When `A` exceeds `C`, the allowance is attributed to the pool's items pro rata by
amount. That changes the trace only, never the total.

---

## 12. Covenant maths and verdicts

For a **maximum leverage** covenant with threshold `T`, debt `D`, covenant
EBITDA `E`:

```
leverage                 = D / E
cushion                  = 1 - D / (T * E)
additional debt capacity = T * E - D
```

For a **minimum interest coverage** covenant with interest `I`:

```
coverage = E / I
cushion  = 1 - (T * I) / E
```

**Verdicts are decided by exact cross-multiplication** — `D ≤ T × E`, never
`D / E ≤ T`. The displayed ratio and cushion are rounded for reading only, so a
borrower exactly at 4.50x is never reported as a breach because of a division
remainder.

| Verdict | Condition |
| --- | --- |
| `PASS` | Cushion at or above the tight band (default **15%**, configurable) |
| `TIGHT` | Cushion between 0 and the tight band |
| `BREACH` | Cushion below 0, or EBITDA ≤ 0 for a leverage test |
| `NOT_COMPUTABLE` | At least one required input carries a reason code |

Thresholds come from a date-ordered schedule, inclusive of each effective date; a
schedule that only starts *after* the test date yields no threshold rather than a
guess. Debt capacity is labelled "under this covenant only" in the UI, because
other covenants, debt baskets and borrowing conditions may still restrict new
debt.

---

## 13. Failing closed

**A missing input is never a zero.** A zero would quietly make a covenant look
safer than the evidence supports. Each unusable input carries a reason code, and
the codes travel up to the scenario and the covenant verdict, so the analyst sees
exactly which fact is missing and which results it affects.

| Reason code | Meaning |
| --- | --- |
| `unapproved_formula` | No approved formula version exists for the deal |
| `ambiguous_mapping` | A required item's mapping is still `review_required` |
| `missing_quarter` | One of the four TTM quarters is neither reported nor derivable |
| `missing_instant` | No balance fact is dated at the test date |
| `incompatible_facts` | Facts exist but cannot be combined |
| `missing_analyst_input` | An item needs an analyst value and has none for this period |
| `unsupported_adjustment` | A scenario includes a clause the reviewer excluded as unsupported |
| `inconsistent_basis` | The window would have to mix restated and originally reported figures |
| `implausible_value` | A derived quarter produced a value the item cannot take |

**Analyst values are bound to a period *and* a basis.** A figure a human
hand-summed is refused for another quarter (`missing_analyst_input`) and refused
on a run built from the other vintage of the filer's figures
(`inconsistent_basis`). The one-basis rule is not weaker for a number a person
typed in than for one the pipeline selected.

**Reproducibility.** A run stores the formula version, source hash, reporting
basis, mapping versions, evaluator version, every fact's accession number, each
pool's working, and a canonical output hash over sorted-key JSON with decimals as
strings. The same inputs and versions always produce the same hash.

---

## 14. One basis per window

This is the subtlest correctness problem in the project and worth stating in
full, because it silently produced a wrong answer in an earlier version.

Teleflex restated 2024 and 2025 when it separated its business. **A filer that
restates rarely republishes every period the restatement affected.** So taking
the most recently filed figure for each period *independently* mixes two
presentations inside one trailing-twelve-month window — and a quarter *derived*
across that seam is a subtraction of two numbers that were never measured the
same way. For this deal it produced a fourth quarter of 2024 with **negative
depreciation**, inside a TTM total that looked entirely ordinary.

```mermaid
flowchart TB
    A["The four quarter ends, back from the test date"] --> B["Cut each year-to-date series<br/>at its restatement boundary"]
    B --> C{"Can the restated figures<br/>build every item?"}
    C -->|yes| D["Basis: as restated"]
    C -->|no| E{"Can the figures as originally<br/>reported build every item?"}
    E -->|yes| F["Basis: as originally reported"]
    E -->|no| G["Commit to whichever resolves more,<br/>report the rest as inconsistent_basis"]
    D --> H{"Is any derived quarter negative<br/>for an item that cannot be?"}
    F --> H
    G --> H
    H -->|yes| I["Refuse: implausible_value"]
    H -->|no| J["TTM window on one basis,<br/>provenance on every fact"]
```

Every item in a run is built on a **single** reporting basis, chosen once for the
whole run: `as_restated` if a complete window can be built from it,
`as_originally_reported` if not, with `inconsistent_basis` for any item that
would need the other vintage. The basis is recorded on the inputs and travels
into the output hash — **two runs that chose differently are not the same
measurement.**

**Arithmetic impossibilities are refused.** A derived quarter is a subtraction of
two cumulative figures, which is where a basis error surfaces as something the
item cannot be: depreciation does not run backwards and a lender does not pay the
borrower interest. A negative derived quarter for such an item is refused as
`implausible_value` rather than summed into a plausible-looking total. A negative
quarter the filer *actually reported* is kept — that is the filer's statement.
Tax expense is deliberately excluded from this rule: a tax benefit is a real
negative, and so is a net loss.

For the golden deal the restated figures cannot produce the window: the restating
10-K reissued the 2024 full year but never reissued the nine months to 29
September 2024, so the fourth quarter has nothing to be derived from. The run
uses the figures as originally reported and says so on the deal screen and in the
audit trail.

Whether the covenant's Consolidated EBITDA should be measured on continuing
operations or on the company as reported is a question about the *contract*, and
`docs/decisions.md` records it as **unresolved**. What the build guarantees is
that whichever reading is right, the window is internally consistent and names
its basis.

---

## 15. Recurrence detection

A credit agreement lets the borrower add back "extraordinary, unusual or
non-recurring" charges. Whether a charge is *actually* non-recurring is a
question about the borrower's history, not about the contract — and it is
answerable from the filings.

`backend/edgar/recurrence.py` is deliberately mechanical, because the alternative
is an opinion. A charge **recurs** when its mapped concept carries a non-zero
annual fact in at least `min_years` (default **3**) of the last `window_years`
(default **4**) fiscal years ending on or before the test date. Both numbers are
configurable, the window examined is reported, and every year's amount and
accession number travels with the finding so a reviewer can disagree with the
*conclusion* rather than with a black box.

Nothing in that module decides what to do about it. The evaluator promotes a
`one_time` component to `aggressive_recurring` when the finding says it recurs,
records the `effective_category` alongside the contractual `category` and the
`recurrence_evidence` string, and the scenario ladder does the rest. When the
contract says one thing and the history says another, **the result shows both.**

That is also why `one_time` and `aggressive_recurring` cannot be one category:
S2 removes the recurring "one-time" charges and keeps the genuinely
non-recurring ones.

---

## 16. Tech stack, with reasons

### Backend — Python 3.11+

| Concern | Choice | Why | Rejected |
| --- | --- | --- | --- |
| Language | **Python 3.11** | Best libraries for HTML parsing, `Decimal`, Pydantic and the LLM SDK | Go — fast, but weaker parsing/LLM tooling |
| API | **FastAPI** + Uvicorn | Typed endpoints and OpenAPI generated straight from the Pydantic models (`/docs`) | Flask — no built-in validation |
| Schema | **Pydantic v2**, `extra="forbid"`, `strict=True` | Rejects any field or type the LLM invents | Free-form JSON checked by hand |
| Arithmetic | **`decimal.Decimal`**, 40-digit working precision | Exact money maths; `4.75` compares exactly | `float` — `0.1 + 0.2 != 0.3` |
| HTML parsing | **BeautifulSoup4 + lxml**, regex on `"Term" means` | Deterministic, free, every position is a character offset | LLM segmentation — costs tokens, untraceable |
| HTTP | **httpx** | Throttled, cached, host-allowlisted EDGAR client | — |
| Storage | **SQLite via SQLAlchemy 2.0** | Deals, versioned formulas, mappings and runs in one file | Postgres — no need for one user |
| Config | **PyYAML** (`backend/mapping.yaml`) | Candidate concepts per item, human-editable | — |
| LLM | **Anthropic SDK**, `claude-opus-5`, tool use with a strict JSON schema | One call per target, one retry carrying validation errors, model id + prompt version logged | LangChain — unnecessary abstraction for one structured call |
| Dates | **python-dateutil** | Fiscal period arithmetic | — |
| Tests | **pytest + Hypothesis** | Property tests prove evaluator invariants, not just examples | Example tests only |

### Frontend — React 18 + TypeScript

| Concern | Choice | Why |
| --- | --- | --- |
| Framework | **React 18 + TypeScript 5.6** | The review screen needs clause highlighting beside each formula component |
| Build | **Vite 6** | Fast dev server, `/api` proxy to the backend |
| Charts | **Recharts 2** | The scenario ladder and cushion comparisons |
| Routing | **None** | One deal on screen at a time; a URL per screen would not help the analyst do anything they cannot already do |
| State | Plain `useState` in `App.tsx` | One deal, one formula version, one run |
| Numbers | **Carried as strings** | The backend computes in exact decimals; a JSON number would quietly turn `4.75` into a float |

### Not used, on purpose

No agents, no vector database, no RAG framework, no chat interface — none of them
make the calculation more correct. No auth, no multi-user accounts, no production
deployment: this is a single-analyst tool.

### External dependencies

| Service | Use | Cost |
| --- | --- | --- |
| SEC EDGAR (`www.sec.gov`) | Credit agreement exhibits | Free, no key |
| SEC XBRL (`data.sec.gov/api/xbrl/companyfacts`) | All reported us-gaap facts per company | Free, no key |
| SEC full-text search (`efts.sec.gov`) | Finding candidate agreements | Free, no key |
| Anthropic API | The one drafting call | Paid; **only** needed to compile a new agreement |

Everything except compiling a new formula — the golden deal, the runs, all four
screens, the whole test suite — works with no API key at all.

---

## 17. Repository layout

```
backend/
  agreement/      fetch, normalise to text with stable offsets, locate sections,
                  definitions graph
    fetch.py        EDGAR exhibit -> NormalisedAgreement
    normalise.py    the single, deterministic text normalisation + source hash
    locate.py       regex location of definitions and the covenant section
    definitions.py  cross-reference graph, resolved to depth 2
  edgar/          EDGAR client with cache and throttle, XBRL facts with
                  provenance, reporting basis, TTM builder, mapping records
    client.py       throttled, cached, host-allowlisted HTTP
    facts.py        facts with provenance; reporting-basis selection
    ttm.py          four-contiguous-quarter windows; one basis per window
    recurrence.py   does a "one-time" charge actually recur?
    mapping.py      the second approval gate
  compiler/       draft request, closed JSON schema, span verifier, accuracy scorer
    prompt.py       SYSTEM prompt + PROMPT_VERSION
    draft.py        the one LLM call, one retry, provenance recorded
    schema_json.py  the closed tool-use JSON schema
    spans.py        every span checked against the agreement text
    score.py        score a draft against a hand-written formula
    aggregate.py    N scorecards over M agreements -> accuracy + stability
  evaluator/      formula language, cap engine, scenarios, covenant maths, verdicts
    vocabulary.py   the closed item vocabulary, categories, scenario definitions
    schema.py       the typed formula language
    money.py        exact Decimal helpers
    inputs.py       value-with-provenance or reason-code, per item
    reasons.py      the reason codes
    caps.py         the cap engine
    scenarios.py    recalculate the whole formula per scenario
    covenant.py     ratios, cushions, debt capacity, verdicts
    approval.py     what blocks a draft from approval
    run.py          one run, the audit trail, the canonical output hash
  api/            FastAPI routes, SQLite storage, the two gates
    main.py         routes and request/response models
    service.py      the gate rules - enforced here, not in the routes
    db.py           SQLAlchemy models
  pipeline.py     the quarterly loop: approved formula + approved mappings on facts
  mapping.yaml    candidate us-gaap concepts per formula item

frontend/         React + TypeScript, four screens
  src/App.tsx           the shell and all state
  src/api.ts            typed wrapper over the Python API
  src/screens/          NewDeal, DealOverview, FormulaReview, StressTesting, AuditTrail
  src/components/       Verdict, Ladder, FactTable, Trace (the drawer)

data/
  golden/teleflex-2025q2/   the one verified deal:
    deal.json                 borrower, CIK, exhibit URL, test date, why chosen
    agreement.txt             the normalised agreement text
    formula.json              the hand-written formula: 17 components, 2 covenants
    mappings.json             verified mappings with written rationales
    companyfacts.json         trimmed XBRL fixture
    ttm_inputs.json           the TTM inputs with accession numbers
    expected.json             the expected result for every scenario
  cache/                    on-disk EDGAR cache (gitignored, re-fetchable)

docs/
  decisions.md              every departure from the PRD and why; known limitations
  evaluation/compiler.md    compiler accuracy - currently unmeasured, and says so
  evaluation/generalisation.md  what broke on agreements other than Teleflex
  verification/teleflex.md  the fact-by-fact worksheet for the golden case

scripts/
  seed_golden.py        load the golden deal through both gates and run it
  build_golden.py       rebuild the hand-written formula from the agreement
  build_inputs.py       rebuild ttm_inputs.json from the committed companyfacts
  build_fixture.py      trim a live companyfacts response into the test fixture
  hand_calc.py          recompute expected.json independently of the evaluator
  verify_teleflex.py    re-derive every figure with no `backend` imports at all
  measure_compiler.py   score the compiler against the golden formulas
  screen_candidates.py  run the real locator over candidate agreements

tests/            219 tests
Makefile          every workflow, one target each
pyproject.toml    deps, pytest config (DeprecationWarning = error)
```

```mermaid
flowchart LR
    EDGAR[("EDGAR<br/>sec.gov")]
    LLM[("Anthropic API<br/>one call per target")]
    subgraph be["backend/"]
        direction TB
        AG["agreement/"]
        ED["edgar/"]
        CO["compiler/"]
        EV["evaluator/"]
        AP["api/"]
    end
    DB[("SQLite<br/>deals, versions,<br/>mappings, runs")]
    UI["frontend/<br/>four screens"]

    EDGAR --> AG
    EDGAR --> ED
    AG --> CO
    CO <--> LLM
    CO --> EV
    ED --> EV
    EV --> AP
    AP <--> DB
    AP <--> UI
```

---

## 18. Data model and API surface

### SQLite tables (`backend/api/db.py`)

| Table | Holds |
| --- | --- |
| `deals` | `id`, `borrower`, `cik`, `exhibit_url`, `source_hash`, `entity_name`, the full `agreement_text`, `notes` |
| `formula_versions` | `deal_id`, `version`, `status`, `source_hash`, the formula `payload` as JSON, the `compile_log` |
| `mappings` | `deal_id`, `formula_item`, the mapping record `payload`, `updated_at` |
| `runs` | `deal_id`, `test_date`, `formula_version`, `evaluator_version`, `output_hash`, `superseded` flag, the full result `payload` |

Storing the whole result payload is deliberate: a stored run is self-describing
and can be re-read without re-deriving anything.

### HTTP routes (`backend/api/main.py`)

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness |
| GET | `/vocabulary` | The closed item vocabulary, categories and scenario definitions, so the UI never hardcodes them |
| GET | `/deals` | List deals |
| POST | `/deals` | Add a deal from a CIK and an exhibit URL |
| GET | `/deals/{id}` | Deal status, including current approval blockers |
| GET | `/deals/{id}/agreement` | The normalised agreement text, for clause highlighting |
| POST | `/deals/{id}/compile` | Run the compile loop — the one LLM step |
| POST | `/deals/{id}/formula` | Store a formula version (e.g. a hand-written one) |
| GET | `/deals/{id}/formula` | List versions |
| GET | `/deals/{id}/formula/{v}` | Read one version |
| POST | `/deals/{id}/formula/{v}/review` | Record per-component and per-covenant review decisions |
| POST | `/deals/{id}/formula/{v}/approve` | **Gate 1.** Refused while any blocker stands |
| POST | `/deals/{id}/formula/{v}/new-draft` | Start a new editable draft from a version |
| GET | `/deals/{id}/mappings` | The mapping table with candidates and statuses |
| POST | `/deals/{id}/mappings/{item}` | **Gate 2.** Verify or mark unavailable, with a rationale |
| GET | `/deals/{id}/test-dates` | Which quarters can be tested from the available facts |
| POST | `/deals/{id}/runs` | Run a test quarter |
| GET | `/deals/{id}/runs` | List runs, with `superseded` flags |
| GET | `/deals/{id}/runs/{run_id}` | One stored run with its full audit trail |

FastAPI generates the typed OpenAPI docs at `/docs` from the same Pydantic
models the evaluator uses, so the API contract and the formula language cannot
drift apart.

---

## 19. The frontend

Four screens, in the order an analyst asks the questions. Each tab is labelled
with the question it answers.

| Screen | Question | What it shows |
| --- | --- | --- |
| **Deal** | How much protection does the lender have? | The finding in a sentence, the four scenarios per covenant, leverage, cushion, debt capacity, the reporting basis, and any unsupported-clause disclosures |
| **Formula review** | Does the formula match the contract? | Agreement text beside the structured formula, the clause highlighted on selection, per-component accept / edit / reject / exclude, and the mapping gate table |
| **Stress testing** | How much rests on adjustments? | Aggressive adjustment dependence, the accepted non-cash share, the scenario ladder, and the components behind each fall |
| **Audit trail** | Can I verify this myself? | Every input with its accession numbers, cap pool workings, mapping rationales, source clauses, every version, and the output hash |

**Calculation trace.** Clicking any figure opens a drawer with its working, down
to the filing it came from: debt ÷ covenant EBITDA = leverage; cushion = 1 − D ÷
(T × E); debt capacity = T × E − D, with each input linked to its fact or clause.

**Styling.** A restrained institutional look: navy and white, muted green for
PASS, amber for TIGHT and NOT_COMPUTABLE, red reserved for BREACH. No decorative
AI animations — evidence and clear labels come first.

---

## 20. Running it

Needs **Python 3.11+** and **Node 20+**.

```bash
make install     # virtualenv, Python deps, npm deps
make test        # the full suite — 219 tests
make demo        # load the golden deal through both gates and run its quarter
```

`make demo` works **offline** from the committed golden fixtures. `make demo-live`
fetches the agreement and the financials from EDGAR instead, and fails loudly if
the agreement text no longer hashes to what the approved formula was written
against.

Then, in two terminals:

```bash
make api         # http://127.0.0.1:8000  (and /docs for the typed API)
make ui          # http://localhost:5173
```

Drafting a formula with the LLM needs Anthropic credentials (`ANTHROPIC_API_KEY`,
or `ant auth login`). Everything else works without them.

### Every make target

| Target | What it does |
| --- | --- |
| `make install` | Virtualenv, Python deps, npm deps |
| `make test` | The full test suite |
| `make demo` | Seed and run the golden deal offline |
| `make demo-live` | The same, fetching from EDGAR |
| `make api` / `make ui` | Backend on `:8000`, frontend on `:5173` |
| `make golden` | Rebuild the hand-written golden formula from the agreement |
| `make inputs` | Rebuild `ttm_inputs.json` from the committed companyfacts |
| `make hand-calc` | Recompute `expected.json` independently of the evaluator |
| `make verify` | Recheck the golden case with no `backend` imports at all |
| `make fixture` | Trim a live companyfacts response into the test fixture |
| `make measure` | Score the compiler against the golden formula (needs credentials); `RUNS=5` for stability |
| `make measure-replay` | Score compiles recorded earlier |
| `make clean` | Drop the local database and build artefacts |

---

## 21. How it is kept honest: tests and metrics

**219 tests**, covering the arithmetic, the cap engine, XBRL handling, the
reporting basis, the compiler, the API and the golden deal end to end. One
further test fetches from EDGAR and is skipped unless `HEADROOM_LIVE=1`.
`DeprecationWarning` is configured as an error.

| Test file | Covers |
| --- | --- |
| `test_arithmetic.py` | Exact threshold boundaries, zero and negative EBITDA, negative cushion |
| `test_caps.py` | Fixed, percentage before/after pool, `greater_of`, shared pools, per-scenario reallocation |
| `test_facts.py` | Duplicate facts, restatements, incompatible units, the `fy`-is-the-filing's-year trap |
| `test_ttm.py` | Missing quarters, derived quarters with and without compatible facts |
| `test_basis.py` | One basis per window, `inconsistent_basis`, `implausible_value` |
| `test_scenarios.py` | The ladder, category promotion, step attribution |
| `test_compiler.py` | Invalid schemas, fabricated spans, drifted offsets, unresolved terms, unsupported constructs |
| `test_fail_closed.py` | Every removed fact produces its correct reason code |
| `test_mapping.py` | The mapping gate and its statuses |
| `test_properties.py` | Hypothesis invariants (below) |
| `test_api.py` | Routes, and that the gates cannot be bypassed |
| `test_golden.py` / `test_integration.py` | The golden deal from ingestion to traced results |

**Hypothesis property tests** prove three evaluator invariants rather than
examples of them: removing a positive add-back never raises the cushion; a
pool's allowance never exceeds its cap; and results never depend on the order
components are listed in.

### Metrics

| Metric | Target | Result |
| --- | --- | --- |
| Scenario consistency | 100% | All four scenarios and both covenants match `scripts/hand_calc.py`, a second implementation that never imports the evaluator |
| Independent verification | 0 differences | `scripts/verify_teleflex.py` imports nothing from `backend` and re-derives every figure from the raw companyfacts JSON using only the standard library |
| Determinism | 100% | One hash across 10 identical runs, across three decimal precisions in three threads, and across a fresh database |
| Span fidelity | 0 fabricated spans accepted | Fabricated quotes, drifted offsets and out-of-range spans are all rejected |
| Fail-closed | 100% | Each removed fact produces its correct reason code; no scenario falls back to zero |
| Recurrence detection | Deterministic, evidence shown | Promotion only on a stated count of fiscal years, with every amount and accession number carried into the result |
| Mapping coverage | Reported | 12 of 12 required items verified — 9 from reported concepts, 3 from sourced analyst values |
| Reporting basis | Single basis per run | Every fact in the golden window carries one basis, no derived quarter is negative, and the snapshot rebuilds from the committed companyfacts |
| Compiler semantic accuracy | Reported | **Not yet measured** — see below |

**Three implementations agree on every figure in the golden table:** the
evaluator, the longhand hand calculation, and the standard-library verification
script. That triangulation is the strongest honesty claim in the project,
because an error would have to be made identically three times in three
different styles.

### The one metric with no number

`docs/evaluation/compiler.md` says, in its first line: *"Status: not yet
measured. No accuracy figure exists for this build."* Running
`make measure RUNS=5` compiles each golden agreement five times and scores every
clause on item, sign, category and cap rule, plus run-to-run stability — but it
needs Anthropic credentials, which the build environment lacked. The harness
exits 2 and writes nothing rather than emitting a placeholder.

This is deliberate and it is the project's attitude in miniature: **an unmeasured
accuracy is worse than an absent one.** Nothing in the repository claims a
compiler accuracy figure. Equally deliberately, no compiler threshold is enforced
in the test suite — a metric the suite enforces is a metric nobody will ever let
fall, which is not the same as a metric that is true.

---

## 22. What it found on the golden deal

**Teleflex Incorporated**, TTM to 29 June 2025, against its Third Amended and
Restated Credit Agreement (EX-10.1 to the 8-K filed 30 June 2025, accession
`0000096943-25-000107`). Covenants: net leverage ≤ 4.50x and interest coverage ≥
3.50x. Net debt at the test date: 1,647,948,000. Every figure is built from the
filings **as originally reported**.

| Scenario | | Covenant EBITDA | Leverage | Cushion | Coverage | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **S0** | Contractual | 894,045,000 | 1.84x | 59.0% | 11.18x | PASS |
| **S1** | Without pro forma | 894,045,000 | 1.84x | 59.0% | 11.18x | PASS |
| **S2** | Without aggressive adjustments | 885,599,000 | 1.86x | 58.6% | 11.08x | PASS |
| **S3** | Conservative EBITDA | 885,599,000 | 1.86x | 58.6% | 11.08x | PASS |

> **Aggressive adjustment dependence: 0.94%. Accepted non-cash share: 31.8%.**
>
> Teleflex's covenant EBITDA is heavily adjusted but it is **not aggressively
> adjusted**. Of the 894m, some 284m comes from impairment and stock
> compensation — non-cash charges a lender normally accepts — and only 8.4m from
> the one add-back a lender would argue with. Strip every aggressive add-back and
> leverage moves from 1.84x to 1.86x. This borrower passes on every scenario, and
> the honest headline is that there is nothing alarming here.

S0 and S1 are identical because this agreement permits no pro forma add-back —
there are no projected cost savings to remove. S2 and S3 are identical because
the only other one-time clause, transaction costs, is recorded nil. The ladder
still has four rungs and the UI says which are empty.

### The one aggressive add-back, and how it was found

Clause (b)(x) adds back "cash restructuring and restructuring related charges",
capped at 5% of EBITDA calculated before that add-back. The contract calls it
one-time. The filings do not:

| Fiscal year | `RestructuringCharges` | Filing |
| --- | ---: | --- |
| 2021 | 14,999,000 | `0000096943-24-000036` |
| 2022 | 18,802,000 | `0000096943-25-000031` |
| 2023 | 4,224,000 | `0000096943-26-000019` |
| 2024 | 14,157,000 | `0000096943-25-000031` |

Reported in **4 of the last 4 fiscal years**, so on the default threshold of 3 of
4 the add-back is judged `aggressive_recurring` and S2 removes it. The test is
deterministic, the threshold configurable, and the years and accession numbers
travel with the result rather than sitting behind an opinion.

### Two retracted claims, and why they matter

That is a weaker finding than it first appeared, and it is reported as it falls
out. **Two earlier versions of this project claimed the borrower sat 2.8% from a
breach on stripped-down EBITDA. Both were wrong, for different reasons:**

1. The TTM window mixed two reporting bases and contained a quarter with
   negative depreciation — the problem [§14](#14-one-basis-per-window) now
   prevents.
2. The taxonomy treated a $240m goodwill impairment as a discretionary
   adjustment. A credit professional would not. Impairment and amortisation of
   acquired intangibles are accepted add-backs, and counting them as aggressive
   **inflated the apparent risk by a factor of thirty** — the problem the revised
   taxonomy in [§10](#10-the-scenario-ladder) now prevents.

Both corrections made the headline *less* interesting. Both are in the
repository, in the README and in `docs/decisions.md`, because a tool whose
findings only ever get more alarming is not measuring anything.

### What it looks like when it cannot answer

Run the same deal at 31 December 2025 and all four scenarios **decline**, each
naming the item that stopped it.

Teleflex tags impairment only in quarters where the amount is non-zero, so no
TTM window can be built mechanically, and the analyst values that filled the gap
were sourced for the period ending 29 June 2025. S0, S1 and S2 report
`missing_analyst_input` naming both dates rather than reusing a stale figure. S3
needs the same impairment value — impairment is an accepted non-cash charge
rather than a discretionary one — so it declines too. It also hits a second wall:
at this date depreciation can only be derived as the restated full year minus the
originally reported nine months, which comes to a quarter of **−33,230,000**. Not
a small number, but the signature of two figures that were never measured the
same way. It is refused as `implausible_value`, both reasons are reported, and
the covenant is `NOT_COMPUTABLE` with no ratio.

An earlier version answered this quarter with a confident **BREACH** built on
that impossible quarter. Declining is the better answer.

---

## 23. Known limitations and what it does not claim

### What it does not claim

- The figures are **an analyst's estimate built from public filings**, not the
  borrower's official compliance numbers.
- The scenarios show **sensitivity to the adjustments the agreement permits**,
  not "true" earnings.
- Debt capacity is **under the one covenant it is shown against**; other
  covenants, debt baskets and borrowing conditions may still restrict new debt.
- None of it is investment advice or a credit rating.

### Limitations

| Limitation | Where it stands |
| --- | --- |
| **Compiler accuracy is unmeasured** | No credentials in the build environment; `docs/evaluation/compiler.md` is blank by design, and `make measure RUNS=5` is the harness waiting to run |
| **One agreement in the golden set** | Five more have been screened and the locator runs over them (`docs/evaluation/generalisation.md`), but a deal is only admitted once the hand-written formula, the stdlib verifier and the hand calculation agree exactly |
| **Continuing operations vs as-reported** | A question about the *contract*, recorded as **unresolved** in `docs/decisions.md`. The build guarantees only that the window is internally consistent and names its basis |
| **Amendments** | One agreement version per deal; amendment tracking is future work |
| **Unsupported constructs** | Flagged, never approximated. The golden agreement was chosen partly because it uses only supported constructs |
| **Correct span, wrong reading** | Span verification cannot catch it; component-level human review and the semantic accuracy metric are the defence |
| **Projected savings are in no filing** | The item is `unavailable` and S0 returns `missing_analyst_input` unless a sourced value is entered |
| **Section location can fail on unusual layouts** | The compile stops with a 422 naming the clause it could not find and the analyst pastes it; the paste is located in the agreement for its real offsets. The fallback is a human, never another LLM call |
| **A negative dependence figure is possible** | S3 drops deductions as well as add-backs, so for an agreement whose deductions outweigh its add-backs, dependence goes negative. Reported as it falls out rather than clamped — it is a true statement that the covenant EBITDA is *lower* than plain EBITDA |

### The rule applied to generalisation fixes

> **A fix must be a statement about how agreements are written, not about one
> document.** Where a fix could only be justified by pointing at a single filer,
> it is recorded in `docs/evaluation/generalisation.md` as a limitation instead.

The C1 control-character fix in the normaliser passes that test: the C1 block is
control characters, they never legitimately appear in prose, and in a filing they
always mean cp1252 punctuation decoded wrongly.

---

## 24. What would come next

1. **Measure the compiler.** `make measure RUNS=5` with credentials, then write
   the real number — accuracy per field and run-to-run stability per clause —
   into `docs/evaluation/compiler.md`.
2. **Admit a second and third golden deal** from the screened candidates
   (Lantheus, Mercury Systems, CACI, Lifetime Brands), each to the same standard:
   hand-written formula, stdlib verifier and hand calculation agreeing exactly.
3. **Amendment tracking** — a deal is a sequence of agreement versions, not one
   document.
4. **Compliance-certificate ingestion** — compare Headroom's estimate against the
   borrower's own reported covenant EBITDA, which is the only real accuracy test
   that exists for the evaluate loop.
5. **Portfolio alerts** when a borrower moves from PASS to TIGHT, or when
   aggressive dependence rises quarter on quarter.

---

## Sources

- [SEC — EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
- [SEC — EDGAR full-text search](https://www.sec.gov/edgar/search/)
- [St. Louis Fed — EBITDA add-backs in debt contracting](https://fedinprint.org/item/fedlwp/94811/original)
- [Covenant Lite — the erosion of covenants in private credit](https://covenantlite.substack.com/p/covenant-lite-22-guardrails-gone)
- [Hebbia — credit agreement software](https://www.hebbia.com/resources/credit-agreement-software)
- [V7 — AI agent for leveraged finance](https://www.v7labs.com/agents/ai-agent-for-leveraged-finance-bankers)
- [Lumonic — covenant compliance software 2026](https://www.lumonic.com/for-ai/best-covenant-compliance-software-private-credit-private-equity-2026)
- The golden agreement: Teleflex Incorporated, EX-10.1 to the 8-K filed
  30 June 2025, accession `0000096943-25-000107`

### In-repo references

| Document | What it holds |
| --- | --- |
| `README.md` | The front door: the finding, how to run it, how it is kept honest |
| `Headroom — PRD.md` | The original specification, build plan and interview talking points |
| `docs/decisions.md` | Every departure from the PRD, every finding that changed the output, known limitations |
| `docs/evaluation/compiler.md` | Compiler accuracy — deliberately without a number until measured |
| `docs/evaluation/generalisation.md` | What broke on other agreements; fixed vs. recorded-as-limitation |
| `docs/verification/teleflex.md` | The fact-by-fact worksheet for the golden case |
