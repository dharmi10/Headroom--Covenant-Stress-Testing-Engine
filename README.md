# Headroom

**A covenant sensitivity engine for private credit.** It shows how much of a
borrower's covenant cushion depends on the add-backs its credit agreement
allows, by recalculating every covenant under alternative EBITDA assumptions.

An LLM is used for exactly one thing: drafting a typed formula from clause
text. A human reviews every component against its clause and approves an
immutable formula version, and approves every financial data mapping. After
those two gates, everything is deterministic arithmetic with a full audit
trail.

```mermaid
flowchart LR
    A["Credit agreement<br/>EDGAR exhibit"] --> B["Typed formula<br/>drafted, then approved"]
    C["XBRL financials<br/>companyfacts"] --> D["TTM inputs<br/>mapped, then approved"]
    B --> E["Four scenarios<br/>recalculated from scratch"]
    D --> E
    E --> F["Verdict, cushion, debt capacity<br/>and a canonical output hash"]
```

---

## Contents

- [What it found on the golden deal](#what-it-found-on-the-golden-deal)
- [Running it](#running-it)
- [How it works](#how-it-works)
- [The scenario ladder](#the-scenario-ladder)
- [One basis per window](#one-basis-per-window)
- [How it is kept honest](#how-it-is-kept-honest)
- [Screens](#screens)
- [Results](#results)
- [Layout](#layout)
- [What this does not claim](#what-this-does-not-claim)

---

## What it found on the golden deal

Teleflex Incorporated, TTM to 29 June 2025, against its Third Amended and
Restated Credit Agreement. Every figure is built from the filings **as
originally reported** — see [One basis per window](#one-basis-per-window).

| Scenario | | Covenant EBITDA | Leverage | Cushion | Coverage | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **S0** | Contractual | 894,045,000 | 1.84x | 59.0% | 11.18x | PASS |
| **S1** | Without pro forma | 894,045,000 | 1.84x | 59.0% | 11.18x | PASS |
| **S2** | Without aggressive adjustments | 885,599,000 | 1.86x | 58.6% | 11.08x | PASS |
| **S3** | Conservative EBITDA | 885,599,000 | 1.86x | 58.6% | 11.08x | PASS |

The covenant caps net leverage at 4.50x; net debt at the test date is
1,647,948,000.

> **Aggressive adjustment dependence: 0.94%. Accepted non-cash share: 31.8%.**
>
> Teleflex's covenant EBITDA is heavily adjusted but it is **not aggressively
> adjusted**. Of the 894m, some 284m comes from impairment and stock
> compensation — non-cash charges a lender normally accepts — and only 8.4m
> from the one add-back a lender would argue with. Strip every aggressive
> add-back and leverage moves from 1.84x to 1.86x. This borrower passes on
> every scenario, and the honest headline is that there is nothing alarming
> here.

That is a weaker finding than it first appeared, and it is reported as it falls
out. Two earlier versions of this README claimed the borrower sat 2.8% from a
breach on stripped-down EBITDA. Both were wrong, for different reasons:

1. the TTM window mixed two reporting bases and contained a quarter with
   negative depreciation — see [One basis per window](#one-basis-per-window);
2. the taxonomy treated a $240m goodwill impairment as a discretionary
   adjustment. A credit professional would not. Impairment and amortisation of
   acquired intangibles are accepted add-backs, and counting them as aggressive
   inflated the apparent risk by a factor of thirty.

### The one aggressive add-back, and how it was found

Clause (b)(x) adds back "cash restructuring and restructuring related charges",
capped at 5% of EBITDA. The contract calls that one-time. The filings do not:

| Fiscal year | `RestructuringCharges` | Filing |
| --- | ---: | --- |
| 2021 | 14,999,000 | `0000096943-24-000036` |
| 2022 | 18,802,000 | `0000096943-25-000031` |
| 2023 | 4,224,000 | `0000096943-26-000019` |
| 2024 | 14,157,000 | `0000096943-25-000031` |

Reported in **4 of the last 4 fiscal years**, so on the default threshold of 3
of 4 the add-back is judged `aggressive_recurring` and S2 removes it. The test
is deterministic, the threshold is configurable, and the years and accession
numbers travel with the result rather than sitting behind an opinion
(`backend/edgar/recurrence.py`).

S0 and S1 are identical because this agreement permits no pro forma add-back:
there are no projected cost savings to remove. S2 and S3 are identical because
the only other one-time clause, transaction costs, is recorded nil. The ladder
still has four rungs and the UI says which are empty.

### Investment risk — Teleflex Incorporated, TTM to 29 June 2025

Evidence, not a recommendation. The same panel is on the Deal screen, built by
`backend/evaluator/summary.py` so the screen, this README and the tests read one
implementation. It adds no arithmetic: every figure below is already in the run.

| | |
| --- | --- |
| **Contractual leverage** (S0) | **1.84x** against a 4.50x cap |
| **Conservative leverage** (S3) | **1.86x** |
| **Aggressive adjustment dependence** | **0.94%** — (S0 − S2) ÷ S0 |
| Accepted non-cash share | 31.8%, reported separately |

**Distance to breach.** How far covenant EBITDA could fall, with net debt held
at 1,647,948,000, before each covenant breaks. The percentage is the cushion:
for both covenant types the headroom over EBITDA reduces exactly to
`1 − D ÷ (T × E)`, which is why the cushion can be read as a distance to breach
(asserted in `tests/test_summary.py`).

| Scenario | Covenant EBITDA | Leverage | Could fall by | of which | Coverage | Could fall by | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **S0** Contractual | 894,045,000 | 1.84x | 527,834,333 | 59.0% | 11.18x | 614,237,500 | PASS |
| **S1** Without pro forma | 894,045,000 | 1.84x | 527,834,333 | 59.0% | 11.18x | 614,237,500 | PASS |
| **S2** Without aggressive | 885,599,000 | 1.86x | 519,388,333 | 58.6% | 11.08x | 605,791,500 | PASS |
| **S3** Conservative | 885,599,000 | 1.86x | 519,388,333 | 58.6% | 11.08x | 605,791,500 | PASS |

**Clauses driving the deterioration.** One, summed across the ladder:

| Clause | Item | Cost to covenant EBITDA |
| --- | --- | ---: |
| (b)(x) | restructuring charges | −8,446,000 |

> **Aggressive adjustments contribute little to the cushion:** removing every one
> of them accounts for 0.94% of covenant EBITDA, and all four scenarios pass.
> Leverage is 1.84x on the agreement's own terms and 1.86x on conservative
> EBITDA.

The closing line is chosen from fixed templates by deterministic thresholds, so
the same figures always produce the same sentence. A test asserts it never uses
the vocabulary of advice.

## Running it

Needs Python 3.11+ and Node 20+.

```bash
make install     # virtualenv, Python deps, npm deps
make test        # the full suite
make demo        # load the golden deal through both gates and run its quarter
```

`make demo` works offline from the committed golden fixtures. `make demo-live`
fetches the agreement and the financials from EDGAR instead, and fails loudly
if the agreement text no longer hashes to what the approved formula was written
against.

Then, in two terminals:

```bash
make api         # http://127.0.0.1:8000  (and /docs for the typed API)
make ui          # http://localhost:5173
```

Drafting a formula with the LLM needs Anthropic credentials
(`ANTHROPIC_API_KEY`, or `ant auth login`). Everything else — the golden deal,
the runs, all four screens, the risk panel, the operating stress and the whole
test suite — works without them.

The one thing credentials unlock besides compiling a new agreement is the
compiler measurement:

```bash
export ANTHROPIC_API_KEY=...   # or: ant auth login
make measure RUNS=5            # writes docs/evaluation/compiler.md
```

Without them it exits 2 and writes nothing, rather than leaving a placeholder
figure behind.

**Reading the code.** [`docs/walkthrough.md`](docs/walkthrough.md) follows every
module in data-flow order and names the functions worth reading closely;
[`docs/interview-qa.md`](docs/interview-qa.md) answers forty questions about the
engineering and the credit reasoning, each pointing at the file that settles
it.

<details>
<summary><b>Every make target</b></summary>

| Target | What it does |
| --- | --- |
| `make install` | Virtualenv, Python deps, npm deps |
| `make test` | The full test suite |
| `make demo` | Seed and run the golden deal offline |
| `make demo-live` | The same, fetching from EDGAR |
| `make api` / `make ui` | Backend on :8000, frontend on :5173 |
| `make golden` | Rebuild the hand-written golden formula from the agreement |
| `make inputs` | Rebuild `ttm_inputs.json` from the committed companyfacts |
| `make hand-calc` | Recompute `expected.json` independently of the evaluator |
| `make verify` | Recheck the golden case with no `backend` imports at all |
| `make fixture` | Trim a live companyfacts response into the test fixture |
| `make measure` | Score the compiler against the golden formula (needs credentials) |

</details>

---

## How it works

Two loops. The compile loop runs once per agreement and ends at an approved
formula version; the evaluate loop runs every test quarter and needs nothing
from the LLM, which is why a rerun is cheap, repeatable and checkable.

```mermaid
flowchart TB
    subgraph compile["COMPILE — once per agreement"]
        direction TB
        A1["Fetch the exhibit from EDGAR"]
        A2["Normalise to one text with stable offsets, hash it"]
        A3["Locate definitions and covenants<br/>regex, no LLM<br/><i>fails loudly: the analyst pastes the clause</i>"]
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

The approved formula version is the only thing that crosses from the compile
loop to the evaluate loop.

### When the layout defeats the locators

Section location is regular expressions over the agreement's own headings and
its `"Term" means` pattern, so an unusual layout fails rather than guessing.
The documented fallback is a person, never a second model call: the compile
stops with a 422 naming the clause it could not find, and the analyst pastes it
from the agreement.

What a paste *is* matters more than it sounds. It is a pointer, not a source.
The paste is matched back into the stored agreement ignoring only whitespace —
exactly what span verification ignores — and the compiler is given the
agreement's own text at the agreement's own offsets, so the spans it drafts
verify like any other. A clause that is not in this agreement, or that appears
in it twice, is refused rather than placed at a best guess: a citation pointing
at text the agreement does not contain is worse than no citation.

### The two gates

Nothing computes until both gates are cleared, and neither can be bypassed by
reaching for a different API route — the rules live in the service layer, not
in the routes.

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

Approval is refused while anything is unresolved: an item outside the
vocabulary, a construct the language cannot express, an unreviewed component or
covenant, two components resolving to the same item, two items mapped to the
same reported concept, or a referenced definition nobody can find.

---

## The scenario ladder

The categories are the ones a credit professional argues about, not a neutral
description of where a charge sits in the accounts.

| Category | What is in it |
| --- | --- |
| `standard` | Interest, taxes, depreciation and amortisation. Nobody disputes these. |
| `accepted_non_cash` | Impairment, amortisation of acquired intangibles, stock-based compensation. Normally allowed — though stock compensation is only *arguably* accepted, since it is a real cost of paying people, and the UI says so. |
| `one_time` | A charge the contract calls unusual or non-recurring **and which the filings do not show recurring**. |
| `aggressive_recurring` | A charge added back as "one-time" that the borrower has reported in most of the last four fiscal years. Decided from the filings, not from the clause. |
| `aggressive_pro_forma` | Projected cost savings, synergies, run-rate adjustments: money the borrower has not earned. |

Each scenario keeps fewer classes, and every one is recalculated from the base
term up — never by subtracting from the one before.

```mermaid
flowchart LR
    S0["<b>S0</b> Contractual<br/>894,045,000<br/>1.84x"]
    S1["<b>S1</b> Without pro forma<br/>894,045,000<br/>1.84x"]
    S2["<b>S2</b> Without aggressive<br/>885,599,000<br/>1.86x"]
    S3["<b>S3</b> Conservative<br/>885,599,000<br/>1.86x"]
    S0 -->|"drop pro forma<br/>none in this agreement"| S1
    S1 -->|"drop recurring one-time<br/>minus 8,446,000"| S2
    S2 -->|"drop remaining one-time<br/>nil here"| S3
```

| Scenario | Keeps | Answers |
| --- | --- | --- |
| S0 Contractual | everything the agreement permits | What does the agreement permit? |
| S1 Without pro forma | all but projected savings | What if the projected savings never arrive? |
| S2 Without aggressive adjustments | all but pro forma and recurring "one-time" | What survives if every aggressive add-back is disallowed? |
| S3 Conservative EBITDA | standard and accepted non-cash | What does the business earn on terms a lender would accept? |

**Aggressive adjustment dependence** is `(S0 − S2) ÷ S0`. The accepted non-cash
share is reported separately, because it is a different argument: a lender
disputing a goodwill impairment add-back is making a much weaker case than one
disputing projected synergies.

**Why recalculating matters.** If a pool capped at 20 holds restructuring of 15
and projected savings of 15, S0 allows 20 and S1 allows the full 15 — not 5.
Subtracting the removed item from S0 would be wrong by 10.

## Hypothetical operating stress

A separate question from the ladder, kept separate everywhere it appears. The
ladder asks what the *contract* permits and recalculates each rung from the
filed figures through the cap engine. This asks what happens if the borrower
simply **earns less**: covenant EBITDA is reduced by 10%, 20% and 30% with net
debt and interest held at the reported figures, and every covenant is re-tested.

> **Hypothetical.** Covenant EBITDA is reduced mechanically. This is a
> sensitivity on the covenant metric, **not a recalculation under the
> agreement**: a cap measured as a percentage of EBITDA would itself shrink as
> EBITDA fell, and modelling that would need a view on which underlying items
> moved — a forecast. Headroom does not forecast.

Only the two ends of the ladder are stressed: S0, the agreement's own terms, and
S3, the terms a lender would accept.

| | EBITDA decline | Covenant EBITDA | Leverage | Cushion | Coverage | Cushion | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **S0** | none (as reported) | 894,045,000 | 1.84x | 59.0% | 11.18x | 68.7% | PASS |
| | −10% | 804,640,500 | 2.05x | 54.5% | 10.06x | 65.2% | PASS |
| | −20% | 715,236,000 | 2.30x | 48.8% | 8.95x | 60.9% | PASS |
| | −30% | 625,831,500 | 2.63x | 41.5% | 7.83x | 55.3% | PASS |
| **S3** | none (as reported) | 885,599,000 | 1.86x | 58.6% | 11.08x | 68.4% | PASS |
| | −10% | 797,039,100 | 2.07x | 54.1% | 9.97x | 64.9% | PASS |
| | −20% | 708,479,200 | 2.33x | 48.3% | 8.86x | 60.5% | PASS |
| | −30% | 619,919,300 | 2.66x | 40.9% | 7.75x | 54.9% | PASS |

**Break-even EBITDA decline** — the fall at which each covenant stops passing:

| Covenant | S0 | S3 |
| --- | ---: | ---: |
| Maximum total net leverage (4.50x) | **59.0%** | **58.6%** |
| Minimum interest coverage (3.50x) | **68.7%** | **68.4%** |

Teleflex would have to lose roughly **three fifths of its covenant EBITDA**
before the leverage covenant broke. A 30% decline is not close to the line, and
the table says so rather than dramatising it.

**The break-even decline is the cushion.** For a maximum ratio the headroom
`E − D/T` over `E` reduces to `1 − D/(T × E)`; for a minimum ratio `E − T×I` over
`E` reduces to `1 − T×I/E`. Both are the cushion, so the cushion already *means*
"the fraction covenant EBITDA can fall before this covenant breaks". It is
computed by the independent route and `tests/test_stress.py` asserts the two
agree — to 30 decimal places rather than bit-exactly, because the two division
orders differ by one unit in the fortieth significant digit. Nothing displayed or
decided depends on digits past the fourth: verdicts are settled by
cross-multiplication, never by comparing cushions.

**At exactly the break-even decline the covenant is not in breach.** The test is
`D ≤ T × E` and equality satisfies it, so the cushion is exactly zero and the
verdict is TIGHT. `tests/test_stress.py` pins that boundary, and the step just
beyond it.

The stress is attached to a finished run and is **outside the output hash**,
like the risk panel: it is a sensitivity on a measurement, not part of one.

## One basis per window

Teleflex restated 2024 and 2025 when it separated its business. A filer that
restates rarely republishes every period the restatement affected, so taking
the most recently filed figure for each period independently mixes two
presentations inside one trailing twelve month window — and a quarter derived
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

For the golden deal the restated figures cannot produce the window: the
restating 10-K reissued the 2024 full year but never reissued the nine months
to 29 September 2024, so the fourth quarter has nothing to be derived from. The
run uses the figures as originally reported, says so on the deal screen and in
the audit trail, and carries the basis into the output hash — two runs that
chose differently are not the same measurement.

Whether the covenant's Consolidated EBITDA should be measured on continuing
operations or on the company as it was reported is a question about the
contract, and `docs/decisions.md` records that it is **unresolved**. What the
build guarantees is that whichever reading is right, the window is internally
consistent and names its basis.

---

## How it is kept honest

**Fail closed.** A missing input is never a zero. Each one carries a reason
code, reported per component and per scenario, so the analyst sees which fact
is missing and which results it affects.

| Reason code | Meaning |
| --- | --- |
| `missing_quarter` | One of the four TTM quarters is neither reported nor derivable |
| `missing_instant` | No balance fact is dated at the test date |
| `incompatible_facts` | Facts exist but cannot be combined |
| `ambiguous_mapping` | A required item's mapping is still `review_required` |
| `missing_analyst_input` | An item needs an analyst value and has none for this period |
| `unsupported_adjustment` | A scenario includes a clause the reviewer excluded as unsupported |
| `unapproved_formula` | No approved formula version exists for the deal |
| `inconsistent_basis` | The window would have to mix restated and originally reported figures |
| `implausible_value` | A derived quarter produced a value the item cannot take |

**Exact arithmetic.** Every amount is a `Decimal` parsed from a string; floats
are rejected at the schema boundary. Verdicts are decided by cross
multiplication (`D ≤ T × E`), never by comparing a rounded ratio, so a borrower
exactly at the threshold is never reported as a breach because of a division
remainder.

**Arithmetic impossibilities refused.** A derived quarter is a subtraction of
two cumulative figures, which is where a basis error surfaces as something the
item cannot be: depreciation does not run backwards and a lender does not pay
the borrower interest. A negative derived quarter for such an item is refused
rather than summed into a plausible-looking total. A negative quarter the filer
actually *reported* is kept — that is the filer's statement.

**Span verification.** A drafted span is rejected unless the agreement text at
its offsets equals the quote. That proves the text exists. It does *not* prove
the clause was read correctly — that is what the component-level review and the
measured semantic accuracy are for.

**Analyst values are bound to a period and a basis.** A figure a human
hand-summed is refused for another quarter (`missing_analyst_input`) and
refused on a run built from the other vintage of the filer's figures
(`inconsistent_basis`). The one-basis rule is not weaker for a number a person
typed in than for one the pipeline selected.

**Reproducibility.** A run stores the formula version, source hash, reporting
basis, mapping versions, evaluator version, every fact's accession number, each
pool's working, and a canonical output hash over sorted-key JSON with decimals
as strings. The same inputs and versions always produce the same hash.

---

## Screens

| Screen | Question | What it shows |
| --- | --- | --- |
| **Deal** | How much protection does the lender have? | The finding in a sentence, the **investment-risk panel**, the four scenarios per covenant, debt capacity, the reporting basis |
| **Formula review** | Does the formula match the contract? | Agreement text beside the formula, clause highlighted on selection, per-component review, the mapping table |
| **Stress testing** | How much rests on adjustments? | Adjustment dependence, the scenario ladder with the components behind each fall, per-scenario component states, and the **hypothetical operating stress** kept separate below it |
| **Audit trail** | Can I verify this myself? | Every input with its accession numbers, cap pool workings, mapping rationales, source clauses, versions and the output hash |

Clicking any figure opens its working, down to the filing it came from.

---

## Results

| Metric | Target | Result |
| --- | --- | --- |
| Scenario consistency | 100% | All four scenarios and both covenants match `scripts/hand_calc.py`, a second implementation that never imports the evaluator |
| Independent verification | 0 differences | `scripts/verify_teleflex.py` imports nothing from `backend` and re-derives every figure from the raw companyfacts JSON using only the standard library |
| Determinism | 100% | One hash across 10 identical runs, across three decimal precisions in three threads, and across a fresh database |
| Span fidelity | 0 fabricated spans accepted | Fabricated quotes, drifted offsets and out-of-range spans are all rejected |
| Fail-closed | 100% | Each removed fact produces its correct reason code; no scenario falls back to zero |
| Recurrence detection | Deterministic, evidence shown | A "one-time" add-back is promoted to aggressive only on a stated count of fiscal years, with every year's amount and accession number carried into the result |
| Mapping coverage | Reported | 12 of 12 required items verified, of which 9 from reported concepts and 3 from sourced analyst values |
| Reporting basis | Single basis per run | Every fact in the golden window carries one basis, no derived quarter is negative, and the snapshot rebuilds from the committed companyfacts |
| Distance to breach | Equals the cushion | Asserted for both covenant types, on round figures exactly and on the golden deal to 30 decimal places — the two division orders differ by one unit in the fortieth significant digit, and the test says so rather than claiming bit equality |
| Operating stress | Reuses the ladder's rules | A zero decline reproduces the unstressed covenant's ratio, cushion and verdict exactly, so the sensitivity cannot drift from the covenant engine. The exact break-even boundary reports TIGHT, not BREACH |
| Analyst prompt | Never advises | The risk panel's closing sentence is chosen from fixed templates by named thresholds, and a test asserts it never uses the vocabulary of advice |
| Disclosed thresholds | Match the compiled formula | Teleflex's 10-K states a 4.50 and a 3.50 to 1.00 covenant; both match the thresholds the compile loop read out of the agreement — see [`docs/evaluation/disclosed-ratios.md`](docs/evaluation/disclosed-ratios.md) |
| Disclosed ratio | No comparison possible | The borrower publishes no covenant ratio value; "EBITDA" appears zero times in the 10-Q for the test date. No proxy was substituted |
| Clause paste | Placed, never trusted | A pasted clause is located in the agreement and drafts spans that verify against it; a paste from another document, one appearing twice, and one too short to place are each refused rather than positioned at a guess |
| Run provenance | Names the revision | Every run carries the rules version and the commit it was built from, and the commit is read only from this project's own checkout — an earlier version walked up into an unrelated repository and a test caught it |
| Compiler semantic accuracy | Reported, **not yet measured** | `make measure RUNS=5` compiles each golden agreement five times and scores every clause on item, sign, category and cap rule, with run-to-run stability. It needs Anthropic credentials, so it is not part of the test suite, and no figure is claimed until it has run — see [`docs/evaluation/compiler.md`](docs/evaluation/compiler.md) |

The suite is **286 tests** covering the arithmetic, the cap engine, XBRL
handling, the reporting basis, the compiler, the clause-paste fallback, the
run's provenance, the risk panel, the hypothetical operating stress, the API
and the golden deal end to end, including Hypothesis
property tests for three evaluator invariants:
removing a positive add-back never raises the cushion, a pool's allowance never
exceeds its cap, and results never depend on the order components are listed
in. One further test fetches from EDGAR and is skipped unless
`HEADROOM_LIVE=1`.

Three implementations agree on every figure in the golden table: the evaluator,
the longhand hand calculation, and the standard-library verification script.

### What it looks like when it cannot answer

Run the same deal at 31 December 2025 and all four scenarios decline, each
naming the item that stopped it.

Teleflex tags impairment only in the quarters where the amount is non-zero, so
no TTM window can be built mechanically, and the analyst values that filled the
gap were sourced for the period ending 29 June 2025. S0, S1 and S2 report
`missing_analyst_input` naming both dates rather than reusing a stale figure.
S3 needs the same impairment value, because impairment is an accepted non-cash
charge rather than a discretionary one, so it declines too. It also hits a
second wall: at this date depreciation can only be derived as the restated full
year minus the originally reported nine months, which comes to a quarter of
−33,230,000 — not a small number, but the signature of two figures that were
never measured the same way. It is refused as `implausible_value`, both reasons
are reported, and the covenant is NOT_COMPUTABLE with no ratio.

An earlier version answered this quarter with a confident BREACH built on that
impossible quarter. Declining is the better answer.

---

## Layout

```
backend/
  agreement/   fetch, normalise to text with stable offsets, locate sections,
               definitions graph
  edgar/       EDGAR client with cache and throttle, XBRL facts with
               provenance, reporting basis, TTM builder, mapping records
  compiler/    draft request, closed JSON schema, span verifier, accuracy scorer
  evaluator/   formula language, cap engine, scenarios, covenant maths, verdicts
  api/         FastAPI routes, SQLite storage, the two gates
  mapping.yaml candidate concepts per formula item
frontend/      React + TypeScript, four screens
data/golden/   one agreement: the hand-written formula, verified mappings with
               rationales, the TTM inputs with accession numbers, and the
               expected result for every scenario
docs/          decisions.md, walkthrough.md, interview-qa.md, the evaluation
               record, and a verification worksheet per golden deal
scripts/       golden formula builder, input snapshot builder, independent
               hand calculation, independent end-to-end verification, demo
               seed, compiler measurement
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

## What this does not claim

The figures are an analyst's estimate built from public filings, not the
borrower's official compliance numbers. The scenarios show sensitivity to the
adjustments the agreement permits, not "true" earnings. Debt capacity is under
the one covenant it is shown against; other covenants, debt baskets and
borrowing conditions may still restrict new debt. None of it is investment
advice or a credit rating.

### Known limitations

| Limitation | Where it stands |
| --- | --- |
| **Compiler accuracy is unmeasured** | The harness is written; it needs `ANTHROPIC_API_KEY` and exits 2 rather than writing a placeholder. [`docs/evaluation/compiler.md`](docs/evaluation/compiler.md) |
| **One agreement in the golden set** | Seven were read in full and none qualified as a second deal. Every pro forma savings clause in the market is time-limited, several caps add an unbounded Regulation S-X allowance, and the add-back amount is certified in a private Compliance Certificate. [`docs/evaluation/second-deal.md`](docs/evaluation/second-deal.md) |
| **S0 and S1 are identical on this deal** | The agreement permits no pro forma add-back, so the ladder's first rung is empty. That is a fact about the contract, not a gap in the engine — but it means the pro forma rung is untested against real data |
| **Seven of seventeen components are `unmapped`** | Real clauses with no XBRL concept. Their amounts are in the borrower's figure and absent from Headroom's, so this covenant EBITDA is structurally **lower** than the borrower's |
| **Continuing operations vs as-reported** | A question about the contract, recorded as **unresolved** in `docs/decisions.md`. The build guarantees only that the window is internally consistent and names its basis |
| **The Acquisition Holiday is not representable** | Only the standing 4.50x is recorded, so a borrower inside a holiday is reported tighter than it is |
| **Capital lease obligations omitted from net debt** | Not separately reported by the filer, so net debt is understated and headroom overstated |
| **Amendments** | One agreement version per deal; amendment tracking is future work |
| **The operating stress does not re-run the cap engine** | It is a sensitivity on the covenant metric, not a recalculation under the agreement, and is labelled hypothetical wherever it appears |

`docs/decisions.md` records every place the implementation departs from the
spec and why, every finding that changed the output, and the known limitations
of the golden deal's mappings. `docs/verification/teleflex.md` is the
fact-by-fact worksheet for the golden case.

### Every document in `docs/`

| Document | What it holds |
| --- | --- |
| [`walkthrough.md`](docs/walkthrough.md) | Every module in data-flow order: what it does, why it is built that way, the rejected alternative, and the functions to be able to explain line by line |
| [`interview-qa.md`](docs/interview-qa.md) | Forty questions — twenty-two engineering, eighteen credit and finance — answered with the file or function that settles each one |
| [`decisions.md`](docs/decisions.md) | Every departure from the PRD, every finding that changed the output, known limitations |
| [`evaluation/compiler.md`](docs/evaluation/compiler.md) | Compiler semantic accuracy — deliberately without a figure until a real compile has run |
| [`evaluation/generalisation.md`](docs/evaluation/generalisation.md) | What broke on agreements other than Teleflex; fixed, versus recorded as a limitation |
| [`evaluation/second-deal.md`](docs/evaluation/second-deal.md) | Why no second golden deal qualified: seven agreements read, three structural blockers |
| [`evaluation/disclosed-ratios.md`](docs/evaluation/disclosed-ratios.md) | Headroom's S0 against what the borrower actually discloses |
| [`verification/teleflex.md`](docs/verification/teleflex.md) | The fact-by-fact worksheet for the golden case |

---

## Sources

- [SEC — EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
- [SEC — EDGAR full-text search](https://www.sec.gov/edgar/search/)
- [St. Louis Fed — EBITDA add-backs in debt contracting](https://fedinprint.org/item/fedlwp/94811/original)
- The golden agreement: Teleflex Incorporated, EX-10.1 to the 8-K filed
  30 June 2025, accession `0000096943-25-000107`
