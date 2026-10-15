# Forty questions, with answers

Twenty-two on engineering, eighteen on credit and finance. Answers are short on
purpose and cite the file or function that settles them, so the follow-up
question can be answered by opening the code rather than by remembering.

Where an answer is "I don't know" or "that is unresolved", it says so. Those are
the answers worth rehearsing most.

---

## Engineering

### 1. Why not let the LLM compute the covenant?

Because finance needs reproducible, auditable numbers and an LLM gives neither.
The same prompt can produce a different figure twice, and no part of the result
can be traced to a rule. So the model does exactly one job — turn clause text
into a typed formula (`backend/compiler/draft.py`) — and after a human approves
that formula and the data mappings, every number comes from deterministic
arithmetic over versioned inputs (`backend/evaluator/`). The proof it worked is
`run.canonical_payload()`: the same inputs and versions always produce the same
hash, across ten runs, three decimal precisions and three threads.

The deeper reason: an LLM that computes the covenant moves the audit surface from
*the arithmetic* to *the model*, and nobody can audit a model the way they can
audit `D ≤ T × E`.

### 2. What does span verification actually prove?

Only that the cited text exists. `backend/compiler/spans.py` checks that the
agreement text at `[start:end]` equals the quote after whitespace normalisation,
so a fabricated quote cannot survive. It does **not** prove the clause was read
correctly — a real span attached to the wrong item passes. That is why
component-level human review exists and why semantic accuracy is measured
separately in `backend/compiler/score.py` rather than inferred from span
fidelity.

### 3. How accurate is the compiler?

**Not yet measured, and the repository claims no figure.** The harness exists —
`make measure RUNS=5` compiles each golden agreement five times and scores every
clause on item, sign, category and cap rule, plus run-to-run stability — but it
needs Anthropic credentials, and without them it exits 2 and writes nothing.
`docs/evaluation/compiler.md` says so in its first line.

Two deliberate choices around it. An invented figure would be worse than the
blank, so nothing is quoted. And no compiler threshold is enforced in the test
suite, because a metric the suite enforces is a metric nobody will ever let fall
— which is not the same as a metric that is true.

The honest caveat on sample size: the dataset is **one agreement**, 17 components
and 2 covenants, because no second deal qualified
(`docs/evaluation/second-deal.md`). An accuracy figure from one agreement is a
starting point, not a claim about the model.

### 4. Why recalculate every scenario from scratch instead of subtracting?

Shared caps. A pool capped at 20 holding restructuring 15 and projected savings
15: S0 totals 30 and allows 20; in S1 the savings are gone and restructuring's
full 15 now fits. Subtracting 15 from S0 gives 5 — wrong by 10. So
`backend/evaluator/scenarios.py` runs the whole formula from the base term up for
every scenario, and `backend/evaluator/caps.py` evaluates each pool *inside* each
scenario. If I could only defend one design decision, it would be this one.

### 5. Why `Decimal` and not float?

A covenant threshold of `4.75` has to compare exactly, and `0.1 + 0.2 != 0.3` is
not an acceptable property for a test that puts a borrower in default. Every
amount is a `Decimal` parsed from a string, and `backend/evaluator/schema.py`
**rejects floats at the schema boundary** via the `Amount` type with
`strict=True`. Numbers cross the wire to the UI as strings for the same reason
(`frontend/src/api.ts`).

### 6. Why decide verdicts by cross-multiplication?

So that a borrower exactly on the line is never reported as a breach because of a
division remainder. `backend/evaluator/covenant.py` tests `D ≤ T × E`, not
`D / E ≤ T`. The displayed ratio and cushion are rounded for reading only. The
boundary is pinned by tests — including `tests/test_stress.py`, where at exactly
the break-even EBITDA decline the covenant is TIGHT (cushion exactly zero) and
not BREACH.

### 7. What makes a run reproducible?

The seam at `backend/evaluator/inputs.py`: the evaluator never fetches anything.
It is handed a resolved `PeriodInputs` where each item either has an exact value
with provenance or a reason code. Everything downstream is a pure function.
`canonical_payload()` then hashes sorted-key JSON with decimals as strings,
excluding wall-clock time and **including every version number** — formula
version, source hash, reporting basis, mapping versions, evaluator version — so a
changed rule changes the hash.

### 8. Why is the formula language closed, and what happens when a clause doesn't fit?

Because an approximated covenant is worse than an absent one. The vocabulary in
`backend/evaluator/vocabulary.py` is a `Literal`, so an item outside it is
`unmapped` and a construct the language cannot express is `unsupported`. Both
block approval (`backend/evaluator/approval.py`) until a reviewer resolves them.
A reviewer may *exclude* an unsupported clause with a note, and it is then
recorded as an `unsupported_adjustment` **disclosure** on every scenario that
would have included it — so an exclusion is never invisible.

### 9. Why locate sections with regex rather than the LLM?

Because it is a parsing problem, not a reasoning problem: the document announces
its own structure in headings and in the `"Term" means` pattern. Regex is free,
instant, deterministic, and traceable to a character offset — and it means the
model is sent a few thousand characters instead of 150 pages
(`backend/agreement/locate.py`). When a layout defeats the patterns the fallback
is **a human pasting the clause, never a second model call**.

### 10. Your prompt asks for temperature 0. Did you get it?

No. Current Claude models reject the sampling parameters outright, and
`docs/decisions.md` records that rather than hiding it. The determinism Headroom
needs was never bought from the sampler: it comes from a closed JSON schema with
`strict: true`, span verification against the source, one retry carrying the
exact validation errors, and human approval of every component. A drafted formula
is a proposal either way.

### 11. Why two approval gates instead of one?

They fail differently. Gate 1 asks "does this formula match the contract?" — a
question about *legal text*, answered by reading a clause beside a component.
Gate 2 asks "is this XBRL concept the contractual item?" — a question about
*accounting*, answered by reading a filing. A reviewer who can do one is not
necessarily the one who should do the other, and collapsing them would hide the
second question behind the first. Both live in `backend/api/service.py`, not in
the routes, so a different route cannot become a way around them.

### 12. Why is the risk panel outside the output hash?

Because rewording a sentence is not a different measurement. The panel
(`backend/evaluator/summary.py`) adds no arithmetic — every figure is already in
the run — so it is attached at the service layer rather than inside `RunResult`,
and `tests/test_summary.py` asserts the hash is unchanged. The hypothetical
operating stress is outside it for the same reason.

### 13. How do you know your arithmetic is right?

Three implementations agree on every figure in the golden table: the evaluator,
`scripts/hand_calc.py` (longhand, never imports the evaluator), and
`scripts/verify_teleflex.py` (imports **nothing** from `backend` and re-derives
every figure from raw `companyfacts` JSON using only the standard library). An
error would have to be made identically three times in three different styles.

### 14. What do the property tests prove that example tests don't?

Three invariants rather than three examples: removing a positive add-back never
raises the cushion; a pool's allowance never exceeds its cap; and results never
depend on the order components are listed in (`tests/test_properties.py`). The
third is the one that matters most — it is what entitles the cap engine to
evaluate pools in a fixed order.

### 15. What is the hardest bug you found?

A TTM window that mixed two reporting bases. Teleflex restated 2024–25, and
taking the most recently filed figure for each period *independently* put two
presentations inside one window. The derived fourth quarter of 2024 came out with
**negative depreciation**, inside a TTM total that looked entirely ordinary — so
the output was plausible and wrong. The fix is one basis per window, chosen once
and carried into the hash, plus refusing a negative derived quarter for an item
that cannot be negative (`backend/edgar/ttm.py`,
`vocabulary.NON_NEGATIVE_FLOW_ITEMS`).

### 16. Why is `fy` from companyfacts not trustworthy?

Because it is the fiscal year of *the report a fact appeared in*, not of the
period it covers. Teleflex's nine-month 2025 fact carries `fy: 2025` while its
six-month 2025 fact carries `fy: 2026`, because the latter was restated later.
Keying quarter compatibility on `fy` splits one year-to-date series in two and
silently loses the quarter at the split — exactly the quarter a TTM window needs.
The key is concept, unit and **start date** (`backend/edgar/facts.py`).

### 17. Why does the system refuse to answer at 31 December 2025?

Because it cannot build the window honestly. Impairment is tagged only in
quarters where it is non-zero, so no TTM window is mechanically derivable, and
the analyst values were sourced for the period ending 29 June 2025 — reusing them
is refused (`missing_analyst_input`). Depreciation can only be derived as the
restated full year minus the originally reported nine months, which comes to
−33,230,000, refused as `implausible_value`. All four scenarios decline and the
covenant is NOT_COMPUTABLE with no ratio. An earlier version answered that
quarter with a confident BREACH built on the impossible quarter; declining is the
better answer.

### 18. Isn't "fail closed" just refusing to do the job?

It is refusing to do the job *wrongly*. A missing input replaced by zero makes a
covenant look safer than the evidence supports, and nothing in the output would
say so. Instead each unusable input carries one of nine reason codes
(`backend/evaluator/reasons.py`) that travel up to the scenario and the verdict,
so the analyst sees **which fact is missing and which results it affects** — and
can then supply a sourced analyst value, which is a real workflow rather than a
dead end.

### 19. How would this scale to 500 deals?

The architecture already splits the way it would need to: the expensive,
non-deterministic, human-reviewed compile runs **once per agreement**, and the
quarterly evaluate loop is pure arithmetic over versioned inputs. So the
quarterly cost of 500 deals is 500 `companyfacts` fetches (cached, one per
company) and 500 pure functions — trivially parallel, no LLM calls at all.

What would actually have to change, in order of urgency:

1. **The human review is the bottleneck, not the compute.** 500 agreements × ~17
   components is ~8,500 clause reviews at Gate 1 plus ~6,000 mapping decisions at
   Gate 2. That is the real cost, and it is why the compiler's measured accuracy
   matters: it decides how much of the review can become spot-checking rather
   than reading every clause.
2. **SQLite → Postgres**, and the `runs` table stops storing the whole payload as
   JSON for every run.
3. **Amendment tracking**, which is already a known gap — a deal is a sequence of
   agreement versions, not one document.
4. **A queue for the quarterly sweep** and alerting on verdict transitions. Not a
   dashboard with agents; a cron job and a diff.

What would *not* change: the two gates, the closed language, the hash. Those get
more valuable at 500 deals, not less.

### 20. Why no RAG, vector database or agents?

None of them makes the calculation more correct. The clause text is located
deterministically by regex, the definitions are resolved by a graph to depth 2,
and the arithmetic is exact — there is no retrieval problem to solve and nothing
for an agent to decide. Adding them would add failure surfaces and remove
traceability. This is an explicit non-goal in the PRD, and it held.

### 21. Why SQLite, and when would that break?

One analyst, one file, and the whole state is inspectable with `sqlite3`
(`backend/api/db.py`). It would break at the first concurrent writer or the first
need for a cross-deal query over run history — so, at roughly the point question
19 describes. Switching is a day's work because the ORM boundary is already
there; doing it now would be infrastructure in search of a user.

### 22. What is the weakest part of the build?

Three, honestly ranked. **The compiler is unmeasured** — the harness is written
and has never run (§3). **The golden set is one deal**, so every generalisation
claim about the locator rests on four further agreements that were read but not
admitted (`docs/evaluation/generalisation.md`,
`docs/evaluation/second-deal.md`). And **seven of the seventeen components on
that one deal are `unmapped` sentinels** — real clauses with no XBRL concept — so
Headroom's covenant EBITDA is structurally lower than the borrower's, which is
recorded but not solved.

---

## Credit and finance

### 23. Why are three of Teleflex's scenarios identical?

They are not quite — it is **two identical pairs**, and the distinction matters
because the two coincidences have different causes:

| | Covenant EBITDA | Leverage |
| --- | ---: | ---: |
| S0 Contractual | 894,045,000 | 1.84x |
| S1 Without pro forma | 894,045,000 | 1.84x |
| S2 Without aggressive | 885,599,000 | 1.86x |
| S3 Conservative | 885,599,000 | 1.86x |

**S0 = S1** because this agreement **permits no pro forma add-back at all**.
There are no projected cost savings to remove, so S1 has nothing to do. That is a
fact about the contract and a genuinely borrower-friendly one — the loosest
category of add-back is simply absent.

**S2 = S3** because the only remaining `one_time` clause is (b)(iv) transaction
costs, and the filings record it as **nil**. So S3 removes a clause worth zero.

The one real step is S1 → S2, which removes clause (b)(x) restructuring: 8,446,000,
the single add-back a lender would argue with. The ladder keeps all four rungs and
the UI says which are empty, because "this agreement has no pro forma add-back" is
information, and collapsing the rungs would hide it.

### 24. Why did your headline change twice?

Because it was wrong twice, in different ways, and both are recorded in
`README.md` and `docs/decisions.md` rather than quietly corrected.

Both earlier versions claimed the borrower sat **2.8% from a breach** on
stripped-down EBITDA.

1. **The first was a data error.** The TTM window mixed two reporting bases and
   contained a quarter with negative depreciation (§15). The fix was one basis per
   window.
2. **The second was a taxonomy error.** The add-back categories treated a $240m
   goodwill impairment as a discretionary adjustment. A credit professional would
   not: impairment and amortisation of acquired intangibles are **accepted**
   add-backs. Counting them as aggressive inflated the apparent risk **by a factor
   of thirty**.

The current figure is 0.94% aggressive adjustment dependence, with the accepted
non-cash share of 31.8% reported **separately**, because a lender disputing a
goodwill impairment add-back is making a much weaker case than one disputing
projected synergies.

What I would want a reviewer to take from this: both corrections made the finding
**less interesting**, and both are in the repository. A tool whose findings only
ever get more alarming is not measuring anything.

### 25. What does this tell me that a financial model doesn't?

A spreadsheet model tells you what leverage *is*, on whatever EBITDA definition
the analyst typed into one cell. It does not tell you **how much of that
definition the contract is doing**, and it has no opinion that is traceable to a
clause.

Four things this does that a model generally does not:

1. **It attributes the cushion to clauses.** The fall from S1 to S2 is
   8,446,000 and the panel names clause (b)(x). A model's EBITDA line has no
   clause behind it.
2. **It decides "one-time" from the filings, not from the label.** Clause (b)(x)
   is called non-recurring by the contract; `RestructuringCharges` is reported in
   4 of the last 4 fiscal years, so the engine promotes it to
   `aggressive_recurring` and shows the years and accession numbers
   (`backend/edgar/recurrence.py`). That is the judgement an analyst would make by
   hand, made mechanically and shown.
3. **It refuses rather than guesses.** A model with a missing quarter produces a
   number. This produces `implausible_value` and declines (§17).
4. **It is reproducible and versioned.** Same inputs, same hash. A spreadsheet
   three quarters later cannot tell you which cell changed or why.

What a model does better: forecasting. This deliberately does not forecast —
which is why the operating stress in `backend/evaluator/stress.py` is labelled
hypothetical and carries the caveat that it does not re-run the cap engine.

### 26. Is Teleflex a risky credit on your numbers?

On these numbers, no, and the tool says so plainly. Leverage is 1.84x against a
4.50x cap, interest coverage 11.18x against a 3.50x floor, and all four scenarios
pass. Covenant EBITDA would have to fall about **59%** before the leverage
covenant broke (`tests/test_stress.py`). The covenant EBITDA is heavily
*adjusted* — 31.8% from impairment and stock compensation — but it is not
aggressively adjusted, at 0.94%.

The caveats that belong with that answer: the figures are an analyst's estimate
from public filings, not the borrower's compliance numbers; seven clauses are
unmapped and so absent from the estimate; and whether EBITDA should be measured
on continuing operations is **unresolved** (§33).

### 27. What is an add-back, and why does it matter so much?

An item the agreement lets the borrower add to GAAP earnings when computing
covenant EBITDA — restructuring costs, stock compensation, impairment, and in
looser deals projected cost savings. It matters because EBITDA is the denominator
of the leverage test, so a loose add-back list raises the denominator and widens
the cushion without the business changing. In the PRD's own example, adding back
15 of restructuring lifts EBITDA from 100 to 115 and the cushion from 10% to
about 22% — **the covenant looks twice as safe and nothing happened**.

### 28. Why measure aggressive dependence against S2 rather than S3?

Because S3 also removes impairment, amortisation of acquired intangibles and
stock compensation, and a lender does not argue with those. Measuring against S3
answers "how much of EBITDA is not plain EBITDA", which is a less useful question
than "how much rests on add-backs someone would dispute". The S3-based metric is
what overstated the golden deal thirtyfold (§24).
`run._aggressive_dependence` uses `(S0 − S2) ÷ S0`, and the accepted non-cash
share is reported separately from the component lines.

### 29. Isn't stock compensation a real cost? Why is it "accepted"?

It is a real cost of paying people, and the project says so rather than filing it
away. It sits in `accepted_non_cash` because that is where the **market** puts it,
not because it is obviously right, and `ARGUABLY_ACCEPTED_ITEMS` flags it so the
UI prints "arguably accepted — stock compensation is a real cost". If you disagree
with the categorisation, the ladder still shows you the figure with and without
it; what the tool refuses to do is hide which side of the line it chose.

### 30. How do you decide a "one-time" charge is actually recurring?

Mechanically, because the alternative is an opinion. A charge recurs when its
mapped concept carries a non-zero **annual** fact in at least 3 of the last 4
fiscal years ending on or before the test date. Both numbers are configurable,
the window examined is reported, and every year's amount and accession number
travels with the finding, so a reviewer can disagree with the conclusion rather
than with a black box (`backend/edgar/recurrence.py`). For Teleflex: FY2021
14,999,000; FY2022 18,802,000; FY2023 4,224,000; FY2024 14,157,000 — 4 of 4.

### 31. How do you know a financial mapping is right?

I don't assume it. An available XBRL concept is a *suggestion*
(`backend/mapping.yaml`); the analyst verifies it with a written rationale before
it can compute (`backend/edgar/mapping.py`). The standing example is in this
deal: the covenant divides by Consolidated Interest Expense **paid in cash**, and
the mapped concept is accrued interest expense. They differ, the rationale says
so, and the covenant's reviewer note repeats it. Auto-mapping the first available
candidate would be the single most likely source of a confidently wrong answer.

### 32. Where could your covenant EBITDA be most wrong?

Ranked, from `docs/evaluation/disclosed-ratios.md`:

1. **Continuing operations versus the group as reported** — unresolved, and the
   largest potential difference.
2. **Reporting basis** — Headroom uses the figures as originally reported because
   the restated ones cannot build the window; Teleflex computes from its current
   books.
3. **Seven unmapped clauses**, whose amounts are in the borrower's figure and not
   in Headroom's — so Headroom is structurally **lower**.
4. **Cash versus accrued interest** in the coverage test.
5. **Capital lease obligations** omitted from net debt — which pushes the other
   way, **overstating** headroom.

Items 3 and 5 pull in opposite directions and the project does not claim to know
the net effect. That is why the output is labelled an estimate.

### 33. What question about this deal can't you answer?

Whether the covenant's Consolidated EBITDA should be measured on **continuing
operations** or on the company as it was reported. Teleflex separated its
business inside the window, so the two readings differ materially. It is a
question about the *contract*, not about the data, and `docs/decisions.md` records
it as **unresolved**. What the build guarantees is that whichever reading is
right, the window is internally consistent and names its basis.

### 34. Does the borrower publish the ratio you estimate? Did you check?

Checked, and no. Teleflex's 10-Q for the test date contains the word "EBITDA"
**zero times**; the FY2025 10-K mentions it only as valuation multiples. What it
does disclose is the **thresholds** — "a maximum total net leverage ratio of 4.50
to 1.00… a minimum interest coverage ratio of 3.50 to 1.00" (accession
`0000096943-26-000019`) — and those match the two thresholds the compile loop read
out of the agreement exactly. So there is no numeric difference to report, and
none was manufactured (`docs/evaluation/disclosed-ratios.md`).

The computed ratio lives in the quarterly Compliance Certificate, which is not a
public filing. That is the normal case for a public filer.

### 35. Teleflex says it was compliant at 31 December 2025 and you decline. Who is right?

Both, and they are not in conflict. Teleflex computed from its own books, on its
own basis, with the add-back amounts its Compliance Certificate certifies — it had
every input. Headroom could not build a TTM window at that date from public XBRL
at all (§17), so it **declines rather than disagrees**. The useful observation is
the shape of it: at the only date where the borrower makes a compliance
statement, Headroom has no answer; at the date where Headroom has an answer, the
borrower makes no statement.

### 36. Why did you not add a second golden deal?

Because none qualified, and forcing one would have meant breaking a rule to
produce a more interesting result. The brief was an agreement permitting
projected cost savings so that S0 and S1 differ. Seven agreements were read in
full and all failed, for three independent reasons
(`docs/evaluation/second-deal.md`):

1. **Every** pro forma savings clause in the market carries a realisation window
   — 12, 18 or 24 months — and the formula language records time-limited savings
   as `unsupported` because it cannot filter a value by the date of a business
   action. Seven for seven.
2. Several caps are a percentage **plus** an unbounded "amount permitted under
   Regulation S-X" tail, which `CapPool` cannot state. Expressing it as a bare
   percentage would understate what the contract permits.
3. Decisively, the add-back **value** does not exist publicly.
   `run_rate_cost_savings` is analyst-only — there is no XBRL concept — and the
   amount is certified in the private Compliance Certificate. So even setting
   aside (1) and (2), S0 and S1 would both decline with
   `missing_analyst_input`: the rung would stay empty for a new reason instead of
   the old one.

The cost of that decision is honest and stated: the compiler measurement has a
sample of one agreement.

### 37. Why does Headroom model two covenants when the 10-K describes three?

Because the contract imposes two. Section 6.09 has (a) Consolidated Total Net
Leverage Ratio ≤ 4.50 and (b) Consolidated Interest Coverage Ratio ≥ 3.50. The
10-K's risk factors also mention "a secured leverage ratio", but the phrase
"Secured Leverage Ratio" appears **zero times** in the 716,914-character exhibit;
the agreement defines `Consolidated Senior Secured Net Leverage Ratio` and uses
it elsewhere, not as a Section 6.09 maintenance covenant. The filing's prose is
looser than the contract, and Headroom follows the contract
(`docs/evaluation/disclosed-ratios.md`).

### 38. What is the Acquisition Holiday and why does it matter?

Section 6.09(a) lets the borrower, on no more than two occasions, raise the
leverage cap from 4.50x to 5.00x for four quarters after an acquisition above
$200,000,000. It is conditional on an **event**, and the formula language's
`schedule` is a list of date-keyed steps, so it cannot be expressed. Only the
standing 4.50x is recorded, which means a borrower inside a holiday is reported
**tighter than it is**. That is disclosed in the covenant's reviewer note and in
`docs/decisions.md` rather than left for someone to discover.

### 39. Can the borrower raise more debt, and how much?

Under this covenant only, `T × E − D` = 4.50 × 894,045,000 − 1,647,948,000 ≈
2,375,254,500 at S0. The UI labels it "under this covenant only" deliberately:
other covenants, debt baskets, the incurrence tests and borrowing conditions may
all restrict new debt, and the interest coverage covenant would also tighten as
new debt raised interest — which this figure does not model. It is a covenant
capacity, not a financing plan.

### 40. If a lender used this and lost money, what would you say in the post-mortem?

That the tool told them what the agreement permitted and how much of the cushion
rested on arguable add-backs, and that it never claimed to do more. Specifically:
the figures were labelled an analyst's estimate from public filings, not
compliance numbers; the scenarios showed sensitivity to permitted adjustments,
not true earnings; debt capacity was under one covenant only; and nothing in it
was a recommendation — `tests/test_summary.py` asserts the analyst prompt never
uses the vocabulary of advice.

The things I would expect to be blamed for, and would accept: the seven unmapped
clauses, the unresolved continuing-operations question, and the fact that the
compiler's semantic accuracy was never measured. All three are written down in
the repository before anyone asks.

---

## The six answers to have word-perfect

1. **Why not let the LLM compute?** Reproducible, auditable numbers — the model
   only drafts a typed formula, behind two human gates (§1).
2. **Why recalculate scenarios?** Shared caps: subtracting from S0 gives the
   wrong answer by the amount a cap frees (§4).
3. **What does span verification prove?** That the text exists, not that it was
   read correctly (§2).
4. **How accurate is the compiler?** Unmeasured, and no figure is claimed. The
   harness is written and needs credentials (§3).
5. **Why did the headline change twice?** A mixed-basis window, then an add-back
   taxonomy that called impairment aggressive. Both made the finding less
   interesting; both are in the repo (§24).
6. **Why are the scenarios identical?** Two pairs, not three: no pro forma
   add-back exists in this agreement, and the only other one-time clause is nil
   (§23).
