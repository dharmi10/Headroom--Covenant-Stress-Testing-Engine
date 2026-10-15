# Disclosed covenant ratios, compared with Headroom's S0

**Outcome: Teleflex discloses no covenant ratio value, so no numeric difference
can be computed. What it does disclose — the two thresholds — matches the
compiled formula exactly.**

The question this file answers is the one a reviewer should ask first: *does the
borrower itself publish the number Headroom estimates, and if so, how far off is
Headroom?* The honest answer for the golden deal is that the borrower publishes
the covenant's **terms** but not its **result**, which is the normal case for a
public filer — the computed ratio lives in the quarterly Compliance Certificate,
which is not filed.

Nothing in the engine, the formula or the mappings was adjusted as a result of
anything in this file.

---

## What Headroom says

Teleflex Incorporated, TTM to 29 June 2025, formula version 1, basis
`as_originally_reported`, output hash
`sha256:e8415b5eeeb9b30b093188b7f1839e7ca9f0faf234959f5547078c79b3144a80`.

| | S0 (contractual) | Threshold | Verdict |
| --- | ---: | ---: | --- |
| Covenant EBITDA | 894,045,000 | — | — |
| Net debt | 1,647,948,000 | — | — |
| **Total net leverage** | **1.8432x** | ≤ 4.50x | PASS |
| **Interest coverage** | **11.1833x** | ≥ 3.50x | PASS |

Net debt is 1,801,645,000 long-term debt plus 100,000,000 current portion less
253,697,000 cash. Interest expense is 79,945,000.

## What Teleflex discloses

### The thresholds — and they match

**Form 10-K for the fiscal year ended 31 December 2025**, accession
`0000096943-26-000019`, filed 27 February 2026, liquidity note:

> "Subject to certain exceptions, we are required to maintain a maximum total
> net leverage ratio of 4.50 to 1.00. We are further required to maintain a
> minimum interest coverage ratio of 3.50 to 1.00. As of December 31, 2025, we
> were in compliance with the covenants in the Credit Agreement."

This is the only quantitative covenant disclosure in the filing, and it is a
genuine check on the compile loop rather than on the arithmetic:

| | Disclosed by Teleflex | In the approved formula | Agree? |
| --- | --- | --- | --- |
| Maximum total net leverage | 4.50 to 1.00 | `4.5` from 2022-09-30 | **yes** |
| Minimum interest coverage | 3.50 to 1.00 | `3.5` from 2022-09-30 | **yes** |

Both thresholds were read out of the agreement text by the compile loop and
frozen into formula version 1 (`data/golden/teleflex-2025q2/formula.json`,
covenants `max_total_net_leverage` and `min_interest_coverage`). The borrower's
own description of its covenant package confirms them independently of the
agreement exhibit.

### No ratio value, anywhere

| Filing | Accession | Period | Ratio value disclosed? |
| --- | --- | --- | --- |
| 10-Q | `0000096943-25-000115` | 2025-06-29 — **the test date** | **No.** The word "EBITDA" appears **0 times**. "Leverage ratio" appears 4 times, every one inside the interest-margin grid ("an applicable margin … subject to adjustments based on our total net leverage ratio"), never as a computed figure |
| 10-Q | `0000096943-25-000138` | 2025-09-28 | **No.** Same pattern; "EBITDA" 0 times |
| 10-K | `0000096943-26-000019` | 2025-12-31 | **No.** Thresholds and a compliance assertion only. "EBITDA" appears 4 times, all of them in the goodwill-impairment discussion about revenue and EBITDA *multiples of comparable businesses*, not about the company's own covenant EBITDA |

So there is no disclosed 1.84x to compare against, and no disclosed covenant
EBITDA to compare against 894,045,000. **The difference is not computable, and
no proxy was substituted for it.**

## The one comparison that can be made, and what it shows

At 31 December 2025 Teleflex asserts it "was in compliance with the covenants in
the Credit Agreement". Headroom, run at the same date, returns
**NOT_COMPUTABLE** on all four scenarios:

```
2025-12-31 headline: NOT_COMPUTABLE
  S0  implausible_value     - DepreciationAndAmortization for the derived quarter
                              2025-09-29..2025-12-31 is -33230000, which this item cannot be
      missing_analyst_input - the analyst value was sourced for the period ending
                              2025-06-29 and cannot be reused for 2025-12-31
```

These two statements do not contradict each other, and it is worth being precise
about why:

- Teleflex computed its ratio from its own books, on its own restated basis,
  with the add-back amounts its Compliance Certificate certifies. It had every
  input.
- Headroom could not build a trailing-twelve-month window at that date from
  public XBRL at all: the only available derivation of the fourth quarter's
  depreciation is the restated full year minus the originally reported nine
  months, which comes to −33,230,000, and the impairment add-back has no
  mechanically derivable quarter because Teleflex tags it only where it is
  non-zero.

Headroom **declines** rather than disagrees. That is the designed behaviour and
the right one: a confident ratio built on a negative quarter of depreciation
would have agreed with Teleflex's "in compliance" by luck, not by measurement.
An earlier version of this project did exactly that and reported a BREACH
(`docs/decisions.md`).

The comparison therefore yields one finding rather than a difference: **at the
only date where the borrower makes a compliance statement, Headroom has no
answer.** At the date where Headroom has an answer, the borrower makes no
statement.

## A discrepancy found in the filing, not in the engine

The FY2025 10-K's risk factors describe the covenant package as:

> "our senior credit agreement also contains financial covenants, including
> covenants requiring maintenance of a consolidated leverage ratio, **a secured
> leverage ratio** and a consolidated interest coverage ratio, calculated in
> accordance with the terms of the senior credit agreement."

That names **three** maintenance covenants. Section 6.09 of the agreement
contains **two**:

- 6.09(a) Consolidated Total Net Leverage Ratio ≤ 4.50 to 1.00
- 6.09(b) Consolidated Interest Coverage Ratio ≥ 3.50 to 1.00

The agreement does define `Consolidated Senior Secured Net Leverage Ratio`, but
the phrase "Secured Leverage Ratio" appears **0 times** in the 716,914-character
exhibit, and the secured ratio is not a Section 6.09 maintenance covenant — it is
used elsewhere in the agreement. The risk factor is a looser description than the
contract supports, probably carried forward from an earlier facility.

Headroom follows the contract, not the narrative, and models the two covenants
Section 6.09 actually imposes. Recorded here because a reviewer comparing the
10-K's prose with Headroom's two covenants would otherwise reasonably suspect a
missing covenant.

## What would explain a gap, if one could be measured

Listed in the order they would most likely matter, so that the next golden deal
with a disclosed ratio can be read against them. None of these is a correction
applied to anything:

1. **Continuing operations versus the company as reported.** Teleflex separated
   its business inside the window. Whether the covenant measures Consolidated
   EBITDA on continuing operations or on the group as reported is a question
   about the contract, recorded as **unresolved** in `docs/decisions.md`. This is
   the largest single source of potential difference.
2. **Reporting basis.** Headroom uses the figures as originally reported because
   the restated figures cannot produce a complete window. Teleflex computes from
   its own current books. A restatement inside the window guarantees the two are
   measuring different things.
3. **Cash interest versus accrued interest.** The covenant divides by
   Consolidated Interest Expense *paid in cash*; the mapped XBRL concept is
   accrued interest expense. Recorded in the mapping rationale for
   `interest_expense` and in the covenant's reviewer note.
4. **Capital Lease Obligations.** Not separately reported by Teleflex and
   therefore omitted from the net-debt numerator, which **understates** net debt
   and so overstates headroom. Recorded in the reviewer note on
   `max_total_net_leverage`.
5. **Unmapped add-back clauses.** Seven of the seventeen components are
   `unmapped` sentinels — real clauses with no XBRL concept to resolve them. Their
   amounts are absent from Headroom's EBITDA and present in Teleflex's, so
   Headroom's covenant EBITDA is structurally **lower** than the borrower's.
6. **The Acquisition Holiday.** The standing 4.50x is recorded; the conditional
   increase to 5.00x for four quarters after a qualifying acquisition is not
   representable, so a borrower inside a holiday is reported tighter than it is.

Points 5 and 6 pull in opposite directions from point 4, and the project does not
claim to know the net effect. That is why the figures are labelled an analyst's
estimate from public filings rather than a compliance number.

## A filer that does disclose its ratio

For contrast, and as evidence that the disclosure gap is about what filers
publish rather than about where to look: **United Parks & Resorts** (CIK
`0001564902`), 10-Q for the quarter ended 31 March 2026, accession
`0001193125-26-217005`:

> "The Debt Agreements permit an unlimited capacity for restricted payments if
> the net total leverage ratio on a pro forma basis does not exceed 4.25 to 1.00
> after giving effect to the payment of any such restricted payment. **As of
> March 31, 2026, the net total leverage ratio as calculated under the Debt
> Agreements was 3.52 to 1.00.**"

That is exactly the kind of sentence this check was looking for. Two reasons it
still does not give Headroom a comparison:

1. **It is a different ratio from the maintenance covenant.** The 3.52x is the
   net *total* leverage ratio used for the restricted-payments test. The
   maintenance covenant is a maximum net *first lien* leverage ratio of 6.25 to
   1.00, and it is **springing** — tested only when revolver drawings exceed 35%
   of commitments. Comparing Headroom's covenant output against 3.52x would be
   comparing two different tests.
2. **The deal was not admitted**, because a springing covenant is conditional on
   a fact the formula language cannot express. See
   [`second-deal.md`](second-deal.md).

The useful generalisation: when a filer does publish a covenant ratio, it is
often the ratio governing a *restricted-payment or incurrence* test rather than
the maintenance covenant, because that is the one investors ask about. A future
disclosed-ratio comparison has to check which ratio it is before differencing
anything.

## Method, so this can be repeated

Searched with EDGAR full-text search (`efts.sec.gov`) and by fetching each
filing's primary document through `backend/edgar/client.py` and normalising it
with `backend/agreement/normalise.py`, then matching:

```
[Ll]everage [Rr]atio      [Cc]overage [Rr]atio      [Cc]onsolidated EBITDA
Adjusted EBITDA           \d\.\d{1,2}\s*(?:to|:)\s*1\.00        \d\.\d{1,2}x
financial covenant        in compliance with
```

over Teleflex's 10-Q for 2025-06-29, 10-Q for 2025-09-28 and 10-K for
2025-12-31, plus the FY2025 10-K in full. The ratio-shaped patterns
(`4.50 to 1.00`, `1.84x`) are what would catch a disclosed value; the only hits
were the four threshold statements quoted above.
