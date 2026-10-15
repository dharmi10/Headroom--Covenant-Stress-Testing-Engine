"""The investment-risk summary.

Two things are worth testing here and neither is cosmetic. First, that
"distance to breach" means what the panel says it means: the fraction covenant
EBITDA can fall before the covenant breaks, computed from the headroom amount,
must equal the cushion computed from the ratio. Second, that the summary stays
out of the canonical payload, because a reworded sentence is not a different
measurement and must not change the output hash.
"""

from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal
from pathlib import Path

import pytest

from backend.evaluator.inputs import PeriodInputs
from backend.evaluator.money import exact
from backend.evaluator.run import evaluate_run
from backend.evaluator.summary import (
    IMMATERIAL_DEPENDENCE,
    MATERIAL_DEPENDENCE,
    risk_summary,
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

#: Words that would turn evidence into advice. The panel must never use them.
ADVICE_WORDS = (
    "buy",
    "sell",
    "hold",
    "invest",
    "recommend",
    "should lend",
    "avoid",
    "attractive",
    "safe",
    "risky",
    "underwrite",
    "we advise",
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


# -- what distance to breach means ------------------------------------------


def agrees(left: Decimal, right: Decimal, places: int = 30) -> bool:
    """Do two algebraically identical quantities agree to ``places``?

    The cushion and the distance to breach are the same number reached by
    different division orders, so at the evaluator's 40 significant digits they
    can differ by one unit in the last place. Agreement to 30 decimal places is
    asserted instead of bit equality, which would be a false claim. Nothing
    displayed or decided depends on digits beyond the fourth: verdicts are
    settled by cross-multiplication, never by comparing cushions.
    """
    with exact():
        return abs(left - right) <= Decimal(1).scaleb(-places)


def test_distance_to_breach_equals_the_cushion_for_both_covenant_types():
    """The identity the panel's label rests on.

    For a maximum ratio the headroom is ``E - D/T``; over ``E`` that is
    ``1 - D/(T*E)``, the cushion. For a minimum ratio it is ``E - T*I`` over
    ``E``, which is ``1 - T*I/E``, the cushion again. The two are computed by
    different routes in the code, so this is a real cross-check.
    """
    version = formula_version(
        ebitda_formula(
            [
                component("interest_expense", "standard"),
                component("income_tax_expense", "standard"),
                component("depreciation_amortization", "standard"),
            ]
        ),
        [leverage_covenant("5.00"), coverage_covenant("3.00")],
    )
    run = evaluate_run(
        version,
        inputs(
            {
                "net_income": "40",
                "interest_expense": "25",
                "income_tax_expense": "10",
                "depreciation_amortization": "25",
                "long_term_debt": "450",
            }
        ),
    )
    summary = risk_summary(run)
    assert summary.covenants, "both covenants should appear"
    for covenant in summary.covenants:
        for distance in covenant.distances:
            # Round figures, so the two routes agree exactly here.
            assert distance.decline_to_breach == distance.cushion, (
                covenant.covenant_id + " " + distance.scenario
            )


def test_distance_to_breach_tracks_the_cushion_on_the_golden_deal(golden_run):
    """The same identity on figures that do not divide cleanly.

    Teleflex's net debt over 4.50 does not terminate, so the cushion and the
    distance to breach differ by one unit in the fortieth significant digit.
    They are the same quantity; the test says so to the precision that exists.
    """
    summary = risk_summary(golden_run)
    checked = 0
    for covenant in summary.covenants:
        for distance in covenant.distances:
            assert distance.cushion is not None
            assert distance.decline_to_breach is not None
            assert agrees(distance.decline_to_breach, distance.cushion), (
                covenant.covenant_id + " " + distance.scenario
            )
            checked += 1
    assert checked == 8, "two covenants over four scenarios"


def test_the_primer_cushion_is_ten_per_cent_and_so_is_the_distance_to_breach():
    """The PRD's own worked example, read through the panel."""
    version = formula_version(
        ebitda_formula(
            [
                component("interest_expense", "standard"),
                component("income_tax_expense", "standard"),
                component("depreciation_amortization", "standard"),
            ]
        ),
        [leverage_covenant("5.00")],
    )
    run = evaluate_run(
        version,
        inputs(
            {
                "net_income": "40",
                "interest_expense": "25",
                "income_tax_expense": "10",
                "depreciation_amortization": "25",
                "long_term_debt": "450",
            }
        ),
    )
    summary = risk_summary(run)
    s0 = summary.covenants[0].distances[0]
    assert s0.ebitda == Decimal(100)
    assert s0.headroom_ebitda == Decimal(10)
    assert s0.decline_to_breach == Decimal("0.1")


def test_a_not_computable_scenario_reports_no_distance():
    version = formula_version(
        ebitda_formula([component("interest_expense", "standard")]),
        [leverage_covenant("5.00")],
    )
    run = evaluate_run(
        version,
        inputs({"net_income": "40", "long_term_debt": "450"}, reasons={"interest_expense": "missing_quarter"}),
    )
    summary = risk_summary(run)
    for distance in summary.covenants[0].distances:
        assert distance.decline_to_breach is None
        assert distance.verdict == "NOT_COMPUTABLE"
    assert summary.prompt_code == "not_computable"


# -- the driving clauses ----------------------------------------------------


def test_drivers_name_the_clause_that_was_removed():
    version = formula_version(
        ebitda_formula(
            [
                component("interest_expense", "standard", clause="(a)(i)"),
                component("run_rate_cost_savings", "aggressive_pro_forma", clause="(b)(xii)"),
            ]
        ),
        [leverage_covenant("5.00")],
    )
    run = evaluate_run(
        version,
        inputs(
            {
                "net_income": "40",
                "interest_expense": "25",
                "run_rate_cost_savings": "15",
                "long_term_debt": "450",
            }
        ),
    )
    summary = risk_summary(run)
    assert [(d.clause, d.item, d.delta) for d in summary.drivers] == [
        ("(b)(xii)", "run_rate_cost_savings", Decimal(-15))
    ]


def test_drivers_ignore_a_component_whose_contribution_rises():
    """A cap freeing room is not counted as deterioration.

    Pool capped at 20 holding restructuring 15 (one_time) and projected savings
    15 (pro forma). S0 allows 20, attributed pro rata: 10 each. S1 drops the
    savings and restructuring's full 15 now fits, so its contribution *rises*
    from 10 to 15. S3 drops one_time and removes it entirely.

    Restructuring is therefore a real driver - at S3 - and its cost must be the
    15 it loses there, not the 10 it would net to if the +5 rise were summed in.
    That difference is the whole point: a cap freeing room explains why an
    earlier fall was smaller, and must not offset a later one.
    """
    version = formula_version(
        ebitda_formula(
            [
                component("restructuring_charges", "one_time", cap_pool="A", clause="(f)"),
                component(
                    "run_rate_cost_savings", "aggressive_pro_forma", cap_pool="A", clause="(g)"
                ),
            ],
            {"A": {"kind": "fixed", "fixed_amount": "20"}},
        ),
        [leverage_covenant("5.00")],
    )
    run = evaluate_run(
        version,
        inputs(
            {
                "net_income": "40",
                "restructuring_charges": "15",
                "run_rate_cost_savings": "15",
                "long_term_debt": "100",
            }
        ),
    )
    summary = risk_summary(run)
    costs = {d.item: d.delta for d in summary.drivers}
    assert costs["run_rate_cost_savings"] == Decimal(-10)
    # -15, not the -10 it would net to if the +5 rise at S1 were summed in.
    assert costs["restructuring_charges"] == Decimal(-15)


# -- the analyst prompt -----------------------------------------------------


def test_the_prompt_is_evidence_and_never_advice(golden_run):
    summary = risk_summary(golden_run)
    lowered = summary.prompt.lower()
    for word in ADVICE_WORDS:
        assert word not in lowered, "the prompt must not say " + repr(word)


def test_the_golden_deal_reports_aggressive_adjustments_as_immaterial(golden_run):
    summary = risk_summary(golden_run)
    assert summary.aggressive_dependence is not None
    assert summary.aggressive_dependence < IMMATERIAL_DEPENDENCE
    assert summary.prompt_code == "aggressive_immaterial"
    assert "0.94%" in summary.prompt
    assert "1.84x" in summary.prompt and "1.86x" in summary.prompt


def test_the_golden_deal_names_clause_b_x_as_the_only_driver(golden_run):
    summary = risk_summary(golden_run)
    assert [(d.clause, d.item) for d in summary.drivers] == [
        ("(b)(x)", "restructuring_charges")
    ]
    assert summary.drivers[0].delta == Decimal("-8446000")


def test_a_breach_once_addbacks_are_removed_is_reported_as_such():
    """S0 passes, S3 breaches: the panel has to say compliance depends on
    add-backs rather than quietly reporting the contractual PASS."""
    version = formula_version(
        ebitda_formula(
            [
                component("interest_expense", "standard", clause="(a)"),
                component(
                    "run_rate_cost_savings", "aggressive_pro_forma", clause="(b)(xii)"
                ),
            ]
        ),
        [leverage_covenant("5.00")],
    )
    # Standard EBITDA 50, contractual 100. Debt 400 passes at 100 (4.00x) and
    # breaches at 50 (8.00x).
    run = evaluate_run(
        version,
        inputs(
            {
                "net_income": "25",
                "interest_expense": "25",
                "run_rate_cost_savings": "50",
                "long_term_debt": "400",
            }
        ),
    )
    summary = risk_summary(run)
    assert summary.covenants[0].contractual_verdict == "PASS"
    assert summary.covenants[0].conservative_verdict == "BREACH"
    assert summary.prompt_code == "breach_without_addbacks"
    assert "breaches in S1" in summary.prompt
    assert "clause (b)(xii)" in summary.prompt
    lowered = summary.prompt.lower()
    for word in ADVICE_WORDS:
        assert word not in lowered


def test_a_contractual_breach_is_stated_first():
    version = formula_version(
        ebitda_formula([component("interest_expense", "standard")]),
        [leverage_covenant("2.00")],
    )
    run = evaluate_run(
        version,
        inputs({"net_income": "40", "interest_expense": "25", "long_term_debt": "450"}),
    )
    summary = risk_summary(run)
    assert summary.covenants[0].contractual_verdict == "BREACH"
    assert summary.prompt_code == "contractual_breach"


def test_material_dependence_names_the_clause_to_review():
    version = formula_version(
        ebitda_formula(
            [
                component("interest_expense", "standard", clause="(a)"),
                component(
                    "run_rate_cost_savings", "aggressive_pro_forma", clause="(b)(xii)"
                ),
            ]
        ),
        [leverage_covenant("20.00")],
    )
    # Projected savings of 20 in a contractual EBITDA of 100: 20% dependence,
    # and the threshold is loose enough that every scenario still passes.
    run = evaluate_run(
        version,
        inputs(
            {
                "net_income": "55",
                "interest_expense": "25",
                "run_rate_cost_savings": "20",
                "long_term_debt": "100",
            }
        ),
    )
    summary = risk_summary(run)
    assert summary.aggressive_dependence is not None
    assert summary.aggressive_dependence >= MATERIAL_DEPENDENCE
    assert summary.prompt_code == "aggressive_material"
    assert "Clause (b)(xii) warrants closer review." in summary.prompt


# -- the summary must not change the measurement ----------------------------


def test_the_summary_is_outside_the_canonical_payload(golden_run):
    """Rewording a sentence must not change the output hash."""
    before = golden_run.output_hash
    payload = golden_run.canonical_payload()
    assert "risk_summary" not in payload
    risk_summary(golden_run)
    assert golden_run.output_hash == before


def test_the_summary_adds_no_arithmetic_of_its_own(golden_run):
    """Every figure in the panel is one the run already decided."""
    summary = risk_summary(golden_run)
    assert summary.aggressive_dependence == golden_run.aggressive_dependence
    assert summary.accepted_non_cash_share == golden_run.accepted_non_cash_share
    for covenant in summary.covenants:
        for distance in covenant.distances:
            stored = golden_run.covenants[distance.scenario][covenant.covenant_id]
            assert distance.ebitda == stored.ebitda
            assert distance.ratio == stored.ratio
            assert distance.cushion == stored.cushion
            assert distance.headroom_ebitda == stored.headroom_amount
            assert distance.verdict == stored.verdict


def test_the_api_payload_carries_the_summary(golden_run):
    """The panel is attached at the service layer, so the stored payload has
    it while the hash does not."""
    payload = golden_run.as_dict()
    assert "risk_summary" not in payload
    payload["risk_summary"] = risk_summary(golden_run).as_dict()
    encoded = json.dumps(payload, sort_keys=True)
    assert "aggressive adjustments contribute little" in encoded.lower()
