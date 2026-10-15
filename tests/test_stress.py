"""The hypothetical operating stress.

The stress is a sensitivity, not a scenario, and these tests pin the three
things that could make it misleading: that it reuses the ladder's own verdict
rules rather than restating them, that the break-even decline is the decline at
which the covenant actually stops passing, and that the boundary is handled
exactly - at precisely the break-even decline the covenant is *not* in breach,
because the test is ``D <= T * E`` and equality satisfies it.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from backend.evaluator.inputs import PeriodInputs
from backend.evaluator.money import ONE, exact
from backend.evaluator.run import evaluate_run
from backend.evaluator.stress import (
    CAVEAT,
    DEFAULT_DECLINES,
    STRESSED_SCENARIOS,
    operating_stress,
)
from backend.pipeline import load_golden
from tests.conftest import (
    component,
    coverage_covenant,
    ebitda_formula,
    formula_version,
    inputs,
    leverage_covenant,
)

GOLDEN = Path("data/golden/teleflex-2025q2")


def agrees(left: Decimal, right: Decimal, places: int = 30) -> bool:
    """Two algebraically identical quantities, to the precision that exists."""
    with exact():
        return abs(left - right) <= Decimal(1).scaleb(-places)


def primer_run(
    *,
    debt: str = "450",
    threshold: str = "5.00",
    interest: str = "25",
    coverage_threshold: str = "3.00",
):
    """The PRD primer: EBITDA 100 from net income 40 + 25 + 10 + 25."""
    version = formula_version(
        ebitda_formula(
            [
                component("interest_expense", "standard"),
                component("income_tax_expense", "standard"),
                component("depreciation_amortization", "standard"),
            ]
        ),
        [
            leverage_covenant(threshold),
            coverage_covenant(coverage_threshold),
        ],
    )
    return evaluate_run(
        version,
        inputs(
            {
                "net_income": "40",
                "interest_expense": interest,
                "income_tax_expense": "10",
                "depreciation_amortization": "25",
                "long_term_debt": debt,
            }
        ),
    )


@pytest.fixture(scope="module")
def golden_run():
    _deal, version, _records = load_golden(GOLDEN)
    snapshot = json.loads((GOLDEN / "ttm_inputs.json").read_text(encoding="utf-8"))
    period = PeriodInputs.model_validate(
        {
            "deal_id": snapshot["deal_id"],
            "test_date": snapshot["test_date"],
            "quarters": snapshot["quarters"],
            "basis": snapshot["basis"],
            "basis_note": snapshot.get("basis_note"),
            "items": snapshot["items"],
        }
    )
    return evaluate_run(version, period, recurrence=snapshot.get("recurrence") or None)


# -- shape ------------------------------------------------------------------


def test_the_stress_covers_only_the_two_ends_of_the_ladder():
    stress = operating_stress(primer_run())
    assert {row.scenario for row in stress.covenants} == set(STRESSED_SCENARIOS)
    assert STRESSED_SCENARIOS == ("S0", "S3")


def test_the_stress_reports_the_three_declines_asked_for():
    stress = operating_stress(primer_run())
    assert DEFAULT_DECLINES == (Decimal("0.10"), Decimal("0.20"), Decimal("0.30"))
    for row in stress.covenants:
        assert [p.decline for p in row.points] == list(DEFAULT_DECLINES)


def test_the_stress_carries_its_caveat():
    """It must never be readable as a ladder rung."""
    stress = operating_stress(primer_run())
    assert stress.caveat == CAVEAT
    assert "Hypothetical" in stress.caveat
    assert "not a recalculation under the agreement" in stress.caveat


# -- the arithmetic ---------------------------------------------------------


def test_ebitda_falls_by_exactly_the_stated_percentage():
    stress = operating_stress(primer_run())
    leverage = next(
        row
        for row in stress.covenants
        if row.scenario == "S0" and row.covenant_type == "max_ratio"
    )
    assert leverage.base_ebitda == Decimal(100)
    assert [p.ebitda for p in leverage.points] == [
        Decimal(90),
        Decimal(80),
        Decimal(70),
    ]


def test_debt_is_held_constant_and_the_ratio_moves_with_ebitda_alone():
    stress = operating_stress(primer_run())
    leverage = next(
        row
        for row in stress.covenants
        if row.scenario == "S0" and row.covenant_type == "max_ratio"
    )
    # Debt 450 throughout: 450/90 = 5.00, 450/80 = 5.625, 450/70 = 6.4285...
    # The last one is computed in the evaluator's own context, because a
    # division at the default 28 digits is a different number from one at 40.
    with exact():
        recurring = Decimal(450) / Decimal(70)
    assert leverage.points[0].ratio == Decimal(5)
    assert leverage.points[1].ratio == Decimal("5.625")
    assert leverage.points[2].ratio == recurring


def test_interest_is_held_constant_in_the_coverage_test():
    stress = operating_stress(primer_run())
    coverage = next(
        row
        for row in stress.covenants
        if row.scenario == "S0" and row.covenant_type == "min_ratio"
    )
    # Interest 25 throughout: 90/25 = 3.6, 80/25 = 3.2, 70/25 = 2.8
    assert [p.ratio for p in coverage.points] == [
        Decimal("3.6"),
        Decimal("3.2"),
        Decimal("2.8"),
    ]
    # Floor is 3.00, so the 30% decline breaches and the 20% does not.
    assert [p.verdict for p in coverage.points] == ["PASS", "TIGHT", "BREACH"]


def test_the_arithmetic_is_decimal_throughout():
    stress = operating_stress(primer_run())
    for row in stress.covenants:
        for point in row.points:
            for value in (point.ebitda, point.ratio, point.cushion):
                assert value is None or isinstance(value, Decimal)


# -- the break-even decline -------------------------------------------------


def test_the_breakeven_decline_is_the_cushion():
    """Both reduce to the same quantity; they are computed by different routes."""
    stress = operating_stress(primer_run())
    for row in stress.covenants:
        assert row.breakeven_decline is not None
        assert row.base_cushion is not None
        assert agrees(row.breakeven_decline, row.base_cushion), row.covenant_id


def test_the_breakeven_decline_on_the_primer_is_ten_per_cent():
    """Debt 450 at a 5.00x cap needs EBITDA of 90, so 100 may fall by 10%."""
    stress = operating_stress(primer_run())
    leverage = next(
        row
        for row in stress.covenants
        if row.scenario == "S0" and row.covenant_type == "max_ratio"
    )
    assert leverage.breakeven_decline == Decimal("0.1")


def test_at_exactly_the_breakeven_decline_the_covenant_is_not_in_breach():
    """The exact-boundary case.

    The test is ``D <= T * E``, so at the break-even decline equality holds and
    the covenant passes its test. The cushion is exactly zero, which the tight
    band reports as TIGHT. A borrower exactly on the line is never reported as
    a breach - that is the whole reason verdicts are decided by
    cross-multiplication rather than by comparing a rounded ratio.
    """
    run = primer_run()
    stress = operating_stress(run, declines=(Decimal("0.1"),))
    leverage = next(
        row
        for row in stress.covenants
        if row.scenario == "S0" and row.covenant_type == "max_ratio"
    )
    point = leverage.points[0]
    assert point.ebitda == Decimal(90)
    assert point.ratio == Decimal(5)
    assert point.cushion == Decimal(0)
    assert point.debt_capacity == Decimal(0)
    assert point.verdict == "TIGHT", "equality satisfies D <= T * E"


def test_one_step_beyond_the_breakeven_decline_breaches():
    """And the boundary is not merely rounded into submission.

    The perturbation is well inside the evaluator's 40 significant digits. A
    smaller one is not resolvable and should not be asserted: at the fortieth
    digit ``5 * 89.99...9`` rounds half-even back to exactly 450, so a
    difference below the working precision legitimately reads as equality.
    """
    run = primer_run()
    # 10% is exactly break-even; a hair more must breach.
    beyond = Decimal("0.10000001")
    stress = operating_stress(run, declines=(Decimal("0.1"), beyond))
    leverage = next(
        row
        for row in stress.covenants
        if row.scenario == "S0" and row.covenant_type == "max_ratio"
    )
    assert leverage.points[0].verdict == "TIGHT"
    assert leverage.points[1].verdict == "BREACH"


def test_a_covenant_already_in_breach_reports_a_negative_breakeven():
    """EBITDA would have to rise, not fall. Reported as it falls out."""
    run = primer_run(debt="600", threshold="5.00")
    stress = operating_stress(run)
    leverage = next(
        row
        for row in stress.covenants
        if row.scenario == "S0" and row.covenant_type == "max_ratio"
    )
    assert leverage.base_verdict == "BREACH"
    assert leverage.breakeven_decline is not None
    assert leverage.breakeven_decline < 0
    assert all(p.verdict == "BREACH" for p in leverage.points)


# -- it must not drift from the ladder --------------------------------------


def test_a_zero_decline_reproduces_the_unstressed_covenant():
    """The strongest check that the stress reuses the ladder's rules.

    At a decline of zero the stress must reproduce the ratio, cushion and
    verdict the run already reported, because it is the same arithmetic.
    """
    run = primer_run()
    stress = operating_stress(run, declines=(Decimal(0),))
    for row in stress.covenants:
        stored = run.covenants[row.scenario][row.covenant_id]
        point = row.points[0]
        assert point.ebitda == stored.ebitda
        assert point.ratio == stored.ratio
        assert point.cushion == stored.cushion
        assert point.verdict == stored.verdict


def test_a_not_computable_scenario_stresses_to_nothing():
    version = formula_version(
        ebitda_formula([component("interest_expense", "standard")]),
        [leverage_covenant("5.00")],
    )
    run = evaluate_run(
        version,
        inputs(
            {"net_income": "40", "long_term_debt": "450"},
            reasons={"interest_expense": "missing_quarter"},
        ),
    )
    stress = operating_stress(run)
    assert stress.covenants, "the rows still exist, so the UI can say why"
    for row in stress.covenants:
        assert row.breakeven_decline is None
        assert all(p.ebitda is None for p in row.points)
        assert all(p.verdict == "NOT_COMPUTABLE" for p in row.points)


# -- the golden deal --------------------------------------------------------


def test_the_golden_deal_survives_a_thirty_per_cent_decline(golden_run):
    """Reported because it is the answer, not because it is interesting.

    Teleflex's cushion is wide, so a 30% fall in covenant EBITDA still passes
    both covenants on both stressed scenarios.
    """
    stress = operating_stress(golden_run)
    assert len(stress.covenants) == 4, "two scenarios over two covenants"
    for row in stress.covenants:
        assert all(p.verdict == "PASS" for p in row.points), row.covenant_id


def test_the_golden_deal_breakeven_declines_are_the_reported_cushions(golden_run):
    stress = operating_stress(golden_run)
    breakevens = {
        (row.scenario, row.covenant_id): row.breakeven_decline for row in stress.covenants
    }
    # Leverage: 59.0% on S0, 58.6% on S3. Coverage: 68.7% and 68.4%.
    assert breakevens[("S0", "max_total_net_leverage")] is not None
    for key, value in breakevens.items():
        stored = golden_run.covenants[key[0]][key[1]]
        assert stored.cushion is not None
        assert value is not None
        assert agrees(value, stored.cushion), key


def test_the_stress_does_not_change_the_output_hash(golden_run):
    """It is a sensitivity on a finished run, not part of the measurement."""
    before = golden_run.output_hash
    payload = golden_run.canonical_payload()
    assert "operating_stress" not in payload
    operating_stress(golden_run)
    assert golden_run.output_hash == before


def test_the_stress_never_touches_the_scenario_ladder(golden_run):
    """S0-S3 EBITDA must be identical before and after a stress is computed."""
    before = {s: result.value for s, result in golden_run.ebitda.items()}
    operating_stress(golden_run)
    after = {s: result.value for s, result in golden_run.ebitda.items()}
    assert before == after
