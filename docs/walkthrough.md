# Walkthrough: every module in data-flow order

Read this once from top to bottom and you will have followed a credit agreement
from an EDGAR URL to a traced verdict. Each entry says **what** the module does,
**why** it is built that way, **what was rejected**, and **which functions you
should be able to explain line by line** — because those are the ones a reviewer
will stop on.

The order is the order data moves, not alphabetical and not the order the files
were written.

```
EDGAR ──> client ──> fetch ──> normalise ──> locate ──> definitions
                                                            │
                                      prompt + schema_json ─┤
                                                            v
                                                  draft ──> spans ──> GATE 1
                                                                        │
EDGAR ──> client ──> facts ──> mapping (GATE 2) ──> ttm ──> inputs      │
                                  recurrence ─────────────┐  │          │
                                                          v  v          v
                                      money ──> caps ──> scenarios ──> covenant
                                                                        │
                                                                   run ─┤──> hash
                                                   summary + stress ────┤
                                                                        v
                                             pipeline ──> service ──> API ──> UI
```

---

## 1. `backend/edgar/client.py` — the only door to the network

**What.** An HTTP client for EDGAR with a descriptive `User-Agent`, an 8
requests/second throttle, a host allowlist (`www.sec.gov`, `data.sec.gov`,
`efts.sec.gov`) and a content-addressed on-disk cache. `OfflineError` when a
document is not cached and the network is switched off.

**Why.** Three separate reasons converge on one module. `data.sec.gov` sends no
CORS headers, so fetching cannot happen in the browser. The SEC's fair-access
policy asks for a descriptive agent and a fair rate, which is a property of the
*client*, not of each caller. And a cached fetch is what makes a quarterly rerun
reproducible offline — the golden deal replays with no network at all.

**Rejected.** Fetching live on every run (unreproducible, and rude to the SEC);
fetching from the frontend (impossible — no CORS); a generic `requests` wrapper
per call site (the throttle would be per-caller and therefore not a throttle).

**Explain line by line:** `get` (cache lookup, throttle, store, the allowlist
check), `_paths` (why the cache key is a hash of the URL, and why body and
metadata are separate files), `Throttle.wait`.

---

## 2. `backend/agreement/fetch.py` — exhibit to normalised text

**What.** Fetches an EDGAR exhibit URL and returns a `NormalisedAgreement`:
text, source hash, and the URL it came from. Validates the URL is an EDGAR
archive path.

**Why.** It is a two-line module on purpose. Fetching and normalising always
happen together, and letting a caller do one without the other is how two
different normalisations end up in the same system — which would silently
invalidate every span offset.

**Rejected.** Letting callers compose `client.document()` with `normalise()`
themselves.

**Explain line by line:** `fetch_agreement`.

---

## 3. `backend/agreement/normalise.py` — the one normalisation

**What.** Turns filed HTML into a single text with stable character offsets, and
hashes it. Inline tags are removed **without inserting anything**; block-level
tags become **exactly one newline**. Typographic quotes become straight quotes,
and the C1 control block (U+0085, U+0091–U+0097) is mapped to the cp1252
punctuation it stands for.

**Why.** Every span in every formula is a character offset into the text this
module produces, so normalisation must be deterministic and must be the **only**
normalisation in the system. The two tag rules are not stylistic: filers wrap
single words in `<font>` tags, so inserting a space there would split a word,
and without a newline at a block boundary the last word of a paragraph joins the
first word of the next. The hash is over the *normalised* text, so a
reformatted-but-byte-different filing does not invalidate an approved formula.

The C1 mapping came from a real filing with U+0093 appearing 636 times where
left double quotes belong. Every defined term in a credit agreement is announced
by a quotation mark, so that document had, as far as the locator was concerned,
**zero definitions**.

**Rejected.** `BeautifulSoup.get_text(separator=" ")` (splits words wrapped in
inline tags); stripping tags with a regex (breaks on attributes containing
`>`); hashing the raw HTML (a cosmetic refiling would invalidate the formula).

**Explain line by line:** `normalise` (the inline/block distinction and why the
order of operations matters), `text_hash`, `normalise_for_comparison` (used by
the span verifier — why comparison normalisation is *looser* than the stored
text).

---

## 4. `backend/agreement/locate.py` — find the clauses, with no LLM

**What.** Regex location of the definitions article, the `"Term" means` /
`"Term":` index, the Consolidated EBITDA definition and the financial covenant
section. Raises `LocationError` rather than guessing.

**Why.** Locating sections is a **parsing** problem, not a reasoning problem:
the document announces its own structure. Regex is free, instant, traceable to a
character offset, and — the point that matters most — it means the LLM is sent
the few thousand characters that matter instead of a 150-page agreement.
`DEFINITION_RE` accepts both house styles (`"Term" means` and `"Term":`), with a
lower-case guard on the colon form so that `"Borrower": LANTHEUS MEDICAL
IMAGING, INC.` — a party list — is not indexed as a definition.

**Rejected.** LLM segmentation (costs tokens, cannot be traced to an offset,
and non-deterministic); sending the whole agreement to the model (expensive and
invites the model to invent structure). When a layout defeats the patterns the
fallback is **a human pasting the clause, never a second model call**.

**The paste is a pointer, not a source.** `locate_pasted` matches the analyst's
clause back into the stored agreement ignoring only whitespace — exactly what
`normalise_for_comparison` ignores — and returns the agreement's own offsets, so
every span drafted from a paste verifies against the agreement like any other.
Sending the paste to the model as the source instead would have produced a
formula whose citations pointed at a document nobody reviewed. Two refusals
follow: a clause that is not in this agreement, and a clause that appears in it
twice (which asks for more surrounding text rather than taking the first match).
A paste under `MIN_PASTE_CHARS` is refused too — a few words match everywhere in
150 pages. `ClauseRequired` carries which section is missing, so the API can ask
for the right clause by name rather than only reporting a failure.

**Explain line by line:** `DEFINITION_RE` (every alternative in it, and the
lower-case guard), `definition_index`, `locate_ebitda_definition`,
`locate_financial_covenants`, `covenant_mentions`, `locate_pasted`.

---

## 5. `backend/agreement/definitions.py` — the definitions graph

**What.** Resolves the defined terms used inside the EBITDA definition, and the
terms those use, to depth 2. Produces `DefinitionNode`s with spans. A term used
but defined nowhere becomes `unresolved_reference`.

**Why.** "Consolidated EBITDA" is written in terms of "Consolidated Net Income",
which is written in terms of more. Resolving deterministically to a fixed depth
means the draft request carries exactly the definitions it needs — fewer tokens,
and no temptation for the model to guess what a term means. Depth 2 is a
judgement: depth 1 misses the terms that matter, depth 3 pulls in most of the
agreement.

`unresolved_reference` **blocks approval**, which is the right outcome: a formula
built on a term nobody can find is not reviewable.

**Rejected.** Full transitive closure (pulls in the whole document); resolving
on demand during drafting (a second LLM round-trip per term).

**Explain line by line:** `resolve_definitions`, `MAX_DEPTH` and why it is 2,
the reference-extraction regex.

---

## 6. `backend/compiler/prompt.py` and `schema_json.py` — the request

**What.** `SYSTEM` instructs the model that it is a transcriber of contract text
into a fixed format, "not an analyst and not a calculator". `PROMPT_VERSION`
(`compile-v1`) is recorded on every draft. `schema_json.py` is the closed
tool-use JSON schema with `strict: true`.

**Why.** The prompt's job is to narrow the task until it is checkable. The model
is given clause text **with its real character offsets** and asked for a typed
formula and nothing else. It is never asked to compute anything and never asked
what a number should be. Versioning the prompt means a formula approved last
quarter still says which instructions produced it.

**Rejected.** Free-form JSON with a hand-written parser (a field the model
invents becomes a silent extra); asking the model for the covenant *result*
(unauditable and non-reproducible — the whole design rejects this).

**Explain line by line:** `SYSTEM`'s rule ordering, and why the schema sets
`additionalProperties: false` everywhere.

---

## 7. `backend/compiler/draft.py` — the one LLM call

**What.** One call per target (the EBITDA definition, then each covenant), at
most one retry carrying the exact validation errors. Records model id, prompt
version and attempt count in `drafted_with`.

**Why.** One call per target keeps each request small and each failure
attributable. The single retry exists because a schema violation is usually
mechanical and the model fixes it when shown the error; a second retry would be
hoping rather than correcting.

**On temperature.** The PRD specifies temperature 0. Current Claude models reject
the sampling parameters outright, so the determinism Headroom needs is not bought
from the sampler. It comes from the closed schema, span verification against the
source, the retry carrying validation errors, and human approval of every
component. **A drafted formula is a proposal either way.** This is written up in
`docs/decisions.md`.

**Rejected.** LangChain (an abstraction layer over one structured call);
multi-agent drafting (more surfaces, no more correctness); temperature 0 (not
available — and it was never where the guarantee came from).

**Explain line by line:** `compile_version`, the retry branch and what it feeds
back, `DEFAULT_MODEL`, and the credential check.

---

## 8. `backend/compiler/spans.py` — proving the citation exists

**What.** Every span in a drafted formula is checked before any human sees it:
the agreement text at `[start:end]` must equal the quote after whitespace
normalisation, or the whole draft is rejected.

**Why.** This is the cheapest possible defence against a fabricated citation,
and it is total: a quote that is not in the document cannot survive it.

**What it does not prove — say this before you are asked.** It proves the cited
text *exists*. It does **not** prove the clause was *read correctly*. A real span
attached to the wrong item passes this check and is caught only by
component-level human review, which is exactly why the compiler's semantic
accuracy is measured separately (`backend/compiler/score.py`) rather than
inferred from span fidelity.

**Rejected.** Trusting the quote without offsets (then the quote is unlocatable);
fuzzy matching above a similarity threshold (a threshold is a licence to drift).

**Explain line by line:** `verify_version`, `verify_span`, and why comparison is
whitespace-normalised but not case-folded.

---

## 9. `backend/evaluator/vocabulary.py` — the closed world

**What.** The item vocabulary, the add-back taxonomy, the scenario definitions,
and four derived sets: `INSTANT_ITEMS`, `ANALYST_ONLY_ITEMS`,
`NON_NEGATIVE_FLOW_ITEMS`, `AGGRESSIVE_CATEGORIES`.

**Why.** Nothing outside these names can enter a formula. A clause item with no
name here is `unmapped`; a construct the language cannot express is
`unsupported`. Both block approval, and that is what makes the language *closed*
rather than merely suggestive.

The taxonomy is the part to understand, because it changed and the change moved
the headline. The categories are **the ones a credit professional argues about**,
not a neutral description of where a charge sits in the accounts. Impairment and
amortisation of acquired intangibles are `accepted_non_cash` — a lender normally
allows them — and counting them as aggressive inflated the apparent risk on the
golden deal **by a factor of thirty**. Stock compensation sits in
`accepted_non_cash` because that is where the market puts it, and
`ARGUABLY_ACCEPTED_ITEMS` flags it anyway, because it is a real cost of paying
people.

`NON_NEGATIVE_FLOW_ITEMS` deliberately excludes tax: a tax benefit is a real
negative, and so is a net loss.

**Rejected.** An open string field for `item` (then nothing is checkable); a
single `aggressive` category (S2 must remove recurring "one-time" charges while
keeping genuinely non-recurring ones, so the two cannot be one category); one
blended "adjustment dependence" number (that is the mistake that overstated the
finding thirtyfold).

**Explain line by line:** `SCENARIO_CATEGORIES`, `AGGRESSIVE_CATEGORIES`,
`NON_NEGATIVE_FLOW_ITEMS` and why tax is absent, `period_type_for`.

---

## 10. `backend/evaluator/schema.py` — the formula language

**What.** The typed JSON format, in Pydantic v2 with `extra="forbid"` and
`strict=True`: `Span`, `Review`, `CapPool`, `Component`, `BaseTerm`,
`EbitdaFormula`, `NetOfCash`, `ItemsSide`, `Covenant`, `ScheduleStep`,
`FormulaVersion`.

**Why.** `extra="forbid"` turns a field the LLM invents into a validation error
instead of a silent extra. `strict=True` plus the `Amount` type **rejects floats
at the boundary**: a threshold of `4.75` has to compare exactly. The validators
are where the language's real rules live — a percentage cap must declare its
basis, every referenced pool must be defined and every defined pool used, a
`max_ratio` must divide *by* EBITDA, a reviewer decision of `edited`, `rejected`
or `excluded_unsupported` **requires a note**, and at most one pool may be
measured `after_pool` because two would depend on each other.

**Rejected.** Dataclasses with manual validation (the rules drift from the
types); floats with an epsilon comparison (an epsilon on a covenant threshold is
a bug waiting for a borrower who sits exactly on the line); allowing two
after-pool pools and solving the simultaneous system (unverifiable against a
contract nobody writes that way).

**Explain line by line:** `Amount` and `_as_decimal`, `CapPool._consistent`,
`EbitdaFormula._pools_match`, `Covenant._shape`, `Covenant.threshold_at`,
`Component.key` and why trace identity is item-plus-clause.

---

## 11. `backend/evaluator/approval.py` — Gate 1

**What.** The list of things that block a draft from becoming an approved
version: `unmapped`, `unsupported`, `unresolved_reference`,
`unreviewed_component`, `unreviewed_covenant`, `duplicate_item`,
`duplicate_concept`, `all_components_rejected`.

**Why.** Approval is what turns a proposal into something a run may use, so the
checks are deliberately unforgiving and **entirely deterministic** — nothing
about approval depends on the model that drafted the formula.

**The one place the spec contradicted itself**, and worth knowing: the PRD lists
`unsupported_adjustment` as a reason that makes a run NOT_COMPUTABLE *and* lets a
reviewer unblock approval by excluding an unsupported component. Both cannot
hold, or the exclusion is pointless. Headroom's resolution: an *unresolved*
sentinel blocks approval; a component the reviewer *excluded with a note* is left
out of the calculation and recorded as an `unsupported_adjustment` **disclosure**
on every scenario that would have included it. The exclusion is never invisible —
it just does not pretend the whole run is unusable (`docs/decisions.md`).

**Rejected.** Warnings instead of blockers (a warning is a blocker nobody
honours); letting an approved version be edited (then "approved" means nothing —
a change starts a new draft).

**Explain line by line:** `approval_blockers`, `duplicate_concept_blockers`,
`BLOCKER_TEXT`.

---

## 12. `backend/edgar/facts.py` — facts that remember where they came from

**What.** Parses one `companyfacts` response into `Fact`s carrying concept,
value, unit, period type with start/end or instant, form, accession number,
filing date, and whether the value was `reported` or `derived`. Also
`choose_basis` / `facts_on_basis` / `basis_conflict` — the reporting-basis
machinery — and `quarter_series`, `instant_at`, `latest_by_period`.

**Why.** Provenance is not decoration: the audit trail's promise is that every
figure names the filing it came from, and that is only possible if provenance
travels with the value from the moment it is parsed. `ACCEPTED_FORMS` keeps the
series to periodic reports and their amendments — a fact first seen in an 8-K or
an S-1 is not part of the quarterly reporting series.

**The subtlety that bit.** The `fy` field in `companyfacts` is the fiscal year of
*the report a fact appeared in*, not of the period it covers. Teleflex's
nine-month 2025 fact carries `fy: 2025` while its six-month 2025 fact carries
`fy: 2026`, because the latter was restated later. Keying compatibility on `fy`
splits one year-to-date series in two and silently loses the quarter at the
split — exactly the quarter a TTM window needs. The compatibility key is
therefore **concept, unit and start date**: a year-to-date series starts on the
first day of its fiscal year, so a shared start date identifies the fiscal year
*from the data* rather than from a label.

**Rejected.** Keying on `fy` (the PRD's literal wording — see
`docs/decisions.md`); storing values without provenance and looking them up later
(the lookup is ambiguous once a restatement exists).

**Explain line by line:** `parse_company_facts`, `choose_basis`,
`facts_on_basis`, `quarter_series`, `latest_by_period`, `ACCEPTED_FORMS`.

---

## 13. `backend/edgar/mapping.py` — Gate 2

**What.** `MappingRecord` per deal per formula item, with status
`review_required` / `verified` / `unavailable`, a written rationale, an optional
analyst value bound to a period **and a basis**, and a mapping version.
`mapping.yaml` supplies candidate concepts.

**Why.** An *available* XBRL concept is not necessarily the *contractual* item.
Interest expense is the standing example: the covenant divides by Consolidated
Interest Expense **paid in cash**, and the mapped concept is accrued interest
expense. So a candidate is a suggestion, and only a `verified` record with a
rationale can feed a computable result.

Analyst values are bound to the period *and* the basis they were sourced on. A
figure a human hand-summed is refused for another quarter
(`missing_analyst_input`) and refused on a run built from the other vintage of
the filer's figures (`inconsistent_basis`). The one-basis rule is not weaker for
a number a person typed in than for one the pipeline selected.

**Rejected.** Auto-mapping the first available candidate (the single most likely
source of a confidently wrong answer); a global mapping table shared across
deals (the same concept can be right for one agreement and wrong for another).

**Explain line by line:** `MappingRecord` validators, `required_items`,
`is_analyst_only`, `duplicate_concept_blockers`, `analyst_value_for`.

---

## 14. `backend/edgar/ttm.py` — four contiguous quarters, exactly

**What.** Builds `PeriodInputs`: every duration item as a sum of exactly four
contiguous quarters ending on the test date, every balance item as a fact dated
exactly at the test date. One reporting basis for the whole run. Anything that
cannot be built that way returns a reason code.

**Why.** This is where "fail closed" is actually implemented. Nothing is
interpolated, pro-rated or defaulted to zero, because a zero would quietly make
a covenant look safer than the evidence supports.

**One basis per window** — the subtlest correctness property in the project. A
filer that restates rarely republishes every period the restatement affected, so
taking the most recently filed figure for each period *independently* mixes two
presentations inside one window — and a quarter *derived* across that seam is a
subtraction of two numbers that were never measured the same way. On the golden
deal that produced a fourth quarter of 2024 with **negative depreciation**,
inside a TTM total that looked entirely ordinary. The basis is chosen once for
the whole run, recorded on the inputs, and carried **into the output hash**: two
runs that chose differently are not the same measurement.

**Arithmetic impossibilities are refused.** A negative derived quarter for an
item in `NON_NEGATIVE_FLOW_ITEMS` is `implausible_value`, not a summand.
Depreciation does not run backwards and a lender does not pay the borrower
interest. A negative quarter the filer *actually reported* is kept — that is the
filer's statement, not an artefact.

**Rejected.** Most-recent-value-per-period independently (mixes bases — this was
a real bug that produced a confident wrong answer); deriving only Q4 as `FY − 9M`
(the PRD's wording; filers report D&A, stock compensation and impairment
year-to-date only, so Q2 and Q3 need the same subtraction); pro-rating a missing
quarter.

**Explain line by line:** `build_period_inputs`, `choose_basis` interaction,
`_quarter_for`, the derived-quarter compatibility check, the
`NON_NEGATIVE_FLOW_ITEMS` guard.

---

## 15. `backend/edgar/recurrence.py` — is a "one-time" charge one-time?

**What.** A charge recurs when its mapped concept carries a non-zero **annual**
fact in at least `min_years` (default 3) of the last `window_years` (default 4)
fiscal years ending on or before the test date. Returns the finding with every
year's amount and accession number.

**Why.** The contract calls a charge "extraordinary, unusual or non-recurring".
Whether it *is* is a question about the borrower's history, not about the
contract, and it is answerable from the filings. The test is deliberately
mechanical because the alternative is an opinion, and the evidence travels with
the finding so a reviewer can disagree with the **conclusion** rather than with a
black box.

The module decides nothing. The evaluator promotes a `one_time` component to
`aggressive_recurring` when the finding says it recurs, keeps the contractual
`category` alongside the `effective_category`, and the ladder does the rest. When
the contract says one thing and the history says another, **the result shows
both**.

**Rejected.** An LLM judgement on whether a charge is recurring (unauditable,
and the filings answer it); a fixed list of "always aggressive" items (that is a
prejudice, not a measurement).

**Explain line by line:** `recurrence_finding`, `DEFAULT_MIN_YEARS` /
`DEFAULT_WINDOW_YEARS`, the evidence string construction.

---

## 16. `backend/evaluator/money.py`, `reasons.py`, `inputs.py` — the boundary

**What.** `money.py`: exact `Decimal` helpers, `PRECISION = 40`, `exact()`,
`div`, `dec_str`, `quantize_ratio`, `quantize_percent`. `reasons.py`: the nine
reason codes. `inputs.py`: `PeriodInputs` / `ItemInput` — each item either has an
exact value with provenance (`reported` / `derived` / `analyst`) or a reason code
explaining why it has none.

**Why.** `inputs.py` is the seam that makes a run reproducible: **the evaluator
never fetches anything**. Hand it the same inputs and the same formula version
and it must produce the same numbers. Quantums exist only for rendering and are
never used in a comparison.

**Rejected.** Floats (`0.1 + 0.2 != 0.3` is not an acceptable property for a
covenant test); `None` meaning "missing" without a code (then the UI cannot say
*which* fact is missing); letting the evaluator call the EDGAR client (couples
arithmetic to the network and destroys reproducibility).

**Explain line by line:** `to_decimal`, `exact`, `div`, `ItemInput.usable`,
`ItemInput.to_reason`, `PeriodInputs.get`.

---

## 17. `backend/evaluator/caps.py` — the cap engine

**What.** For a pool, with `E` the EBITDA from every other component in that
scenario, `A` the pool's included items, `F` a fixed amount and `p` a
percentage:

| kind | cap `C` |
| --- | --- |
| `fixed` | `F` |
| `percentage`, before pool | `p × E` |
| `percentage`, after pool | `p × E ÷ (1 − p)` |
| `greater_of` | `max(F, percentage cap)` |

Allowed is `min(A, max(C, 0))`.

**Why.** The after-pool form is the algebra of the clause "calculated after
giving effect to such add-backs": solve `x ≤ p(E + x)` for `x`. `max(C, 0)` is
why a negative `E` gives a cap of zero rather than a negative allowance. A
`before_pool` percentage is measured "prior to giving effect to **all** such
add-backs", so its `E` excludes every pooled allowance, not just its own; an
`after_pool` percentage's `E` includes the other pools'. With at most one
after-pool pool the evaluation order is fixed and the result is independent of
the order components happen to be listed in — a property a Hypothesis test
proves.

Over-cap allowance is attributed pro rata by amount, which changes **the trace
only, never the total**.

**Rejected.** Applying caps once and reusing across scenarios (wrong whenever a
pool is shared — see the next module); two after-pool pools (mutually dependent;
rejected as `unsupported` at the schema).

**Explain line by line:** `evaluate_pools`, the after-pool algebra, the pro-rata
attribution, `PoolResult`.

---

## 18. `backend/evaluator/scenarios.py` — recalculate, never subtract

**What.** Runs the whole formula from the base term up for each of S0–S3:
components, deductions, exclusions and caps. Promotes `one_time` to
`aggressive_recurring` where recurrence says so. Produces `EbitdaResult` with a
`ComponentLine` per clause.

**Why — the single most important "why" in the codebase.** It is tempting to
compute S0 once and subtract. That is wrong whenever a cap is shared. A pool
capped at 20 holding restructuring 15 and projected savings 15: S0 totals 30 and
allows 20; in S1 the savings are gone and restructuring's full 15 now fits.
Subtracting 15 from S0 would give 5 — **wrong by 10**. If you can only explain
one design decision, explain this one.

**Rejected.** Subtracting removed items from S0; mutating one result into the
next (`ComponentLine` is frozen).

**Explain line by line:** `evaluate_ebitda`, the category filter via
`includes_category`, the promotion branch and `effective_category`,
`ComponentLine.state`.

---

## 19. `backend/evaluator/covenant.py` — ratios and verdicts

**What.** `build_side` (sum items, net cash up to the cap), `_max_ratio`,
`_min_ratio`, `retest_at_ebitda`, `worst_verdict`.

**Why.** **Verdicts are decided by cross-multiplication**: `D ≤ T × E`, never
`D / E ≤ T`. The displayed ratio and cushion are rounded for reading only, so a
borrower exactly at 4.50x is never reported as a breach because of a division
remainder. The edge cases are explicit and each is a judgement you should be able
to defend: `E ≤ 0` on a leverage test is BREACH (no finite ratio, and the
covenant cannot be satisfied); negative interest is `incompatible_facts`; zero
interest is PASS with a cushion of 1 (no interest to cover means no exposure).

`retest_at_ebitda` is the public entry point the operating stress uses, so the
stress reuses these rules rather than restating them.

**Rejected.** Comparing rounded ratios; treating `E ≤ 0` as NOT_COMPUTABLE
(the covenant genuinely cannot be met); clamping a negative cushion to zero.

**Explain line by line:** `_max_ratio` and `_min_ratio` in full — every branch —
plus `build_side`'s cash-netting cap and `worst_verdict`'s ordering (`PASS <
TIGHT < NOT_COMPUTABLE < BREACH`).

---

## 20. `backend/evaluator/run.py` — one run, and the hash

**What.** `evaluate_run` composes scenarios × covenants, computes
`aggressive_dependence` = `(S0 − S2) ÷ S0`, `accepted_non_cash_share`, and the
step attributions, then takes a **canonical output hash** over sorted-key JSON
with every decimal as a string.

**Why.** A run is a pure function of an approved version and a resolved input
set — nothing in it fetches, caches or guesses. `canonical_payload` deliberately
excludes wall-clock time and deliberately **includes every version number**, so a
changed rule changes the hash. That is the whole reproducibility claim in one
method.

`aggressive_dependence` measures against **S2, not S3**, and that is a correction
rather than a preference: measuring against S3 counted impairment and stock
compensation as aggressive, which a lender does not, and overstated the golden
deal's risk thirtyfold. `accepted_non_cash_share` is reported separately because
it is a different argument, and it is summed from the component lines rather than
from a scenario difference, because no pair of scenarios isolates that class.

**Rejected.** Hashing the full `as_dict()` including timestamps (never
reproducible); one blended dependence figure; computing the accepted non-cash
share as `S2 − S3` (S2 still holds the genuinely non-recurring one-time charges).

`EVALUATOR_VERSION` is the rules version joined to the commit the run was built
from, resolved by `backend/evaluator/provenance.py`. The rules version is a claim
a human makes about behaviour; the commit is what someone checks out to
reproduce the figure. Both go into the canonical payload. The commit is read from
`.git` with the standard library, and only from **this project's own** checkout:
the first version walked up the tree until it found a `.git`, and a test caught
it quoting an unrelated repository's commit — provenance that reads as real and
is not. It identifies a commit, not a working tree, and the module's docstring
says so.

**Rejected.** A hand-bumped constant alone (two builds with different arithmetic
look identical in the trail); the commit alone (an arithmetic change is invisible
in a shallow clone); shelling out to `git` (a subprocess on every import, buying
nothing the file read does not).

**Explain line by line:** `evaluate_run`, `canonical_payload`, `canonical_hash`,
`_aggressive_dependence`, `_accepted_non_cash_share`, `_steps`,
`provenance.project_root`, `provenance.evaluator_version`.

---

## 21. `backend/evaluator/summary.py` — the risk panel

**What.** Turns a finished run into the investment-risk panel: contractual
against conservative leverage, dependence, distance to breach per scenario, the
driving clauses, and one neutral sentence chosen from fixed templates by named
thresholds.

**Why.** It **adds no arithmetic** — every figure is already in the run — and it
is attached at the service layer rather than inside `RunResult` so it stays out
of the canonical payload: rewording a sentence is not a different measurement.
Distance to breach *is* the cushion (the headroom over EBITDA reduces to
`1 − D/(T × E)`), computed by the independent route so a test can assert the two
agree — which is what entitles the UI to label the cushion that way.

**Rejected.** Writing the sentence per deal (then it is not reproducible);
putting the summary in the hash; any wording that advises an action — a test
asserts the vocabulary of advice never appears.

**Explain line by line:** `risk_summary`, `_prompt`'s threshold ladder,
`_drivers` and why a *rising* contribution is not a driver.

---

## 22. `backend/evaluator/stress.py` — the hypothetical

**What.** Reduces S0's and S3's covenant EBITDA by 10%, 20% and 30% with net
debt and interest held constant, re-tests through `retest_at_ebitda`, and reports
the break-even decline.

**Why, and the caveat you must volunteer.** The ladder is a statement about the
**contract**; this is a sensitivity on the **covenant metric**. It does not
re-run the cap engine, so it is **not** a recalculation under the agreement: a
cap written as a percentage of EBITDA would itself shrink as EBITDA fell.
Modelling that would need a view on which underlying items moved — a forecast,
and Headroom does not forecast. So it is labelled hypothetical everywhere, has a
dashed border and a "not a scenario" tag in the UI, and carries its caveat in the
payload.

**Rejected.** Making it a fifth scenario (it is not a statement about the
contract); re-deriving the inputs downward (that is a forecast); restating the
verdict rules locally (a zero-decline test asserts it reproduces the unstressed
covenant exactly, which is what proves no drift).

**Explain line by line:** `operating_stress`, `CAVEAT`, the break-even
derivation, `retest_at_ebitda`'s reuse.

---

## 23. `backend/pipeline.py` — where the two loops meet

**What.** `load_sources`, `propose_mappings`, `test_dates_for`,
`recurrence_findings`, `run_quarter`, `coverage`, `all_blockers`, `load_golden`,
`write_inputs_snapshot`.

**Why.** The only place the compile loop and the evaluate loop touch, and the
only thing that crosses is an **approved formula version**. Keeping that seam
narrow is why a quarterly rerun needs nothing from the LLM and is therefore
cheap, repeatable and checkable.

**Explain line by line:** `run_quarter` (the order: sources → basis → inputs →
recurrence → evaluate), `coverage`, `load_golden`.

---

## 24. `backend/api/service.py`, `db.py`, `main.py` — gates, storage, routes

**What.** `service.py` holds the gate rules; `db.py` four SQLAlchemy tables
(`deals`, `formula_versions`, `mappings`, `runs`); `main.py` nineteen typed
routes.

**Why.** The rules live in the **service layer, not the routes**, so they hold
however the operation is reached — a second route cannot become a way around
Gate 1. An approved version is immutable; approving a new version marks runs
built on the old one `superseded` rather than deleting them; a mapping decision
creates a new version. Runs store the whole result payload, so a stored run is
self-describing and re-readable without re-deriving anything.

**Rejected.** Validation in the route handlers (duplicated and divergent);
deleting superseded runs (destroys the audit trail); Postgres (one user, one
file).

**Explain line by line:** `approve_version`, `decide_mapping`, `execute_run`,
`store_draft`, `sync_mappings`, and `main.py`'s `_handle` exception mapping.

---

## 25. `frontend/` — four screens

**What.** `App.tsx` (shell and all state, no router), `api.ts` (typed wrapper,
every number a string), `format.ts` (display only), four screens, and the
`Trace` drawer.

**Why.** Numbers cross the wire as **strings** because the backend computes in
exact decimals and a JSON number would quietly turn `4.75` into a float.
`format.ts` only decides how an already-computed number is read, so a rounding
choice in the UI can never move a verdict. No router, because there is one deal
on screen at a time. Status is never carried by colour alone — every verdict has
a word.

**Rejected.** Recomputing anything client-side; `number` in the JSON; Streamlit
(weak for span-level review).

**Explain line by line:** `api.ts`'s number-as-string convention,
`FormulaReview`'s span highlighting, `Trace`'s `ebitdaTrace` / `covenantTrace`.

---

## 26. `backend/compiler/score.py` and `aggregate.py` — measuring the compiler

**What.** `score.py` compares a drafted formula with a hand-written one, field
by field (`item`, `sign`, `category`, `cap_rule`; covenant `type`, `items`,
`thresholds`, `net_of_cash`). `aggregate.py` combines N scorecards over M
agreements into accuracy per field plus run-to-run stability per clause.

**Why.** Span verification proves a citation exists and says nothing about
whether the clause was read correctly. This is where that second question is
answered, **measured rather than asserted**, with the dataset size stated and the
failures listed. One compile is an anecdote, so the harness runs N times and
reports stability as well as accuracy.

**Why no threshold is enforced in the test suite.** A compiler metric the suite
enforces is a metric nobody will ever let fall, which is not the same as a metric
that is true.

**Rejected.** Inferring semantic accuracy from span fidelity; asserting a
threshold in CI; reporting a single run.

**Explain line by line:** `score_version`, `FieldComparison`,
`aggregate_scorecards`, and the stability calculation.

---

## 27. `scripts/` — the independent checks

| Script | Why it exists |
| --- | --- |
| `hand_calc.py` | Writes the covenant arithmetic longhand and **never imports the evaluator**, so `expected.json` comes from a second implementation rather than from the code under test |
| `verify_teleflex.py` | Imports **nothing** from `backend` and re-derives every figure from the raw `companyfacts` JSON with only the standard library |
| `seed_golden.py` | Loads the golden deal **through the real service layer**, so the demo exercises both gates instead of inserting an approved row |
| `measure_compiler.py` | Runs the compiler N times and writes the measurement; **exits 2 and writes nothing** without credentials |
| `screen_candidates.py` | Screens candidate agreements mechanically before the expensive hand-written work |
| `build_golden.py`, `build_inputs.py`, `build_fixture.py` | Rebuild the golden artefacts from source |

**Why this matters more than it looks.** Three implementations agree on every
figure in the golden table — the evaluator, the longhand hand calculation, and
the standard-library verifier. An error would have to be made identically three
times in three different styles. That triangulation is the strongest honesty
claim in the project.

**Explain line by line:** `hand_calc.scenario` (and why it duplicates the cap
logic on purpose), `verify_teleflex`'s quarter derivation, `seed_golden`'s
`_rewind_to_draft`.

---

## The ten functions to know cold

If you only prepare ten, prepare these:

1. `normalise.normalise` — why inline and block tags differ
2. `locate.DEFINITION_RE` — both house styles, and the lower-case guard
3. `spans.verify_span` — what it proves and what it does not
4. `caps.evaluate_pools` — the after-pool algebra
5. `scenarios.evaluate_ebitda` — why recalculating beats subtracting
6. `covenant._max_ratio` — cross-multiplication and the `E ≤ 0` branch
7. `ttm.build_period_inputs` — one basis per window, and the negative-quarter refusal
8. `facts.choose_basis` — why the key is the start date, not `fy`
9. `run.canonical_payload` — what is in the hash and what is excluded
10. `recurrence.recurrence_finding` — a mechanical test with its evidence attached

## Further reading in this repo

| Document | What it holds |
| --- | --- |
| [`decisions.md`](decisions.md) | Every departure from the PRD and why; known limitations |
| [`evaluation/compiler.md`](evaluation/compiler.md) | Compiler accuracy |
| [`evaluation/generalisation.md`](evaluation/generalisation.md) | What broke on other agreements |
| [`evaluation/second-deal.md`](evaluation/second-deal.md) | Why no second golden deal qualified |
| [`evaluation/disclosed-ratios.md`](evaluation/disclosed-ratios.md) | Headroom's S0 against what the borrower discloses |
| [`verification/teleflex.md`](verification/teleflex.md) | The fact-by-fact worksheet |
| [`interview-qa.md`](interview-qa.md) | Forty questions, with answers citing files and functions |
