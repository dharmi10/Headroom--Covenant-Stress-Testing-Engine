"""The investment-risk summary: the evidence a credit analyst would put in a memo.

This module adds no new arithmetic. Every figure in it is already in the run -
the scenario EBITDAs, the ratios, the cushions, the step attributions - and the
job here is to put them in the order an analyst reads them and to say, in one
neutral sentence, what the evidence shows.

**It is not a recommendation.** The sentence it produces states what the numbers
are and, where one clause dominates, names the clause worth reading again. It
never says whether to lend, hold or sell, and the wording is chosen from a fixed
set of templates by deterministic thresholds rather than written per deal, so
two runs with the same figures always produce the same sentence.

**Distance to breach and the cushion are the same number.** For a maximum
leverage covenant the headroom in EBITDA terms is ``E - D/T``, so as a fraction
of EBITDA that is ``1 - D/(T*E)``, which is the cushion. For a minimum coverage
covenant it is ``E - T*I`` over ``E``, which is ``1 - T*I/E``, the cushion
again. So the cushion already *means* "the fraction covenant EBITDA can fall
before this covenant breaks". It is computed here by the independent route, from
the headroom amount, and ``tests/test_summary.py`` asserts the two agree - which
is what entitles the UI to label the cushion as distance to breach.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from backend.evaluator.covenant import CovenantResult
from backend.evaluator.money import ZERO, dec_str, div, exact, quantize_percent, quantize_ratio
from backend.evaluator.run import RunResult
from backend.evaluator.vocabulary import SCENARIO_IDS, SCENARIO_LABELS

#: Below this share, the run says aggressive add-backs contribute little. It is
#: a presentation threshold only: it chooses which sentence is shown and changes
#: no figure. One per cent of covenant EBITDA is roughly the point below which
#: the add-back cannot move a leverage ratio by a hundredth of a turn.
IMMATERIAL_DEPENDENCE = Decimal("0.01")

#: At or above this share, the summary names the largest driving clause and says
#: it warrants closer review.
MATERIAL_DEPENDENCE = Decimal("0.10")


@dataclass
class ScenarioDistance:
    """One scenario's distance to breach for one covenant."""

    scenario: str
    label: str
    ebitda: Decimal | None
    ratio: Decimal | None
    cushion: Decimal | None
    #: Covenant EBITDA could fall by this much, in money, before the covenant
    #: breaks. ``None`` when the scenario is not computable.
    headroom_ebitda: Decimal | None
    #: The same distance as a fraction of this scenario's covenant EBITDA.
    decline_to_breach: Decimal | None
    verdict: str

    def as_dict(self) -> dict[str, object]:
        return {
            "scenario": self.scenario,
            "label": self.label,
            "ebitda": None if self.ebitda is None else dec_str(self.ebitda),
            "ratio": None if self.ratio is None else dec_str(self.ratio),
            "ratio_display": None if self.ratio is None else dec_str(quantize_ratio(self.ratio)),
            "cushion": None if self.cushion is None else dec_str(self.cushion),
            "headroom_ebitda": None
            if self.headroom_ebitda is None
            else dec_str(self.headroom_ebitda),
            "decline_to_breach": None
            if self.decline_to_breach is None
            else dec_str(self.decline_to_breach),
            "decline_to_breach_display": None
            if self.decline_to_breach is None
            else dec_str(quantize_percent(self.decline_to_breach)),
            "verdict": self.verdict,
        }


@dataclass
class Driver:
    """One clause behind a fall between scenarios."""

    component: str
    item: str
    clause: str | None
    delta: Decimal

    def as_dict(self) -> dict[str, object]:
        return {
            "component": self.component,
            "item": self.item,
            "clause": self.clause,
            "delta": dec_str(self.delta),
        }


@dataclass
class CovenantRisk:
    """The risk panel for one covenant."""

    covenant_id: str
    covenant_name: str | None
    covenant_type: str
    threshold: Decimal | None
    contractual_ratio: Decimal | None
    conservative_ratio: Decimal | None
    contractual_verdict: str
    conservative_verdict: str
    distances: list[ScenarioDistance] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "covenant_id": self.covenant_id,
            "covenant_name": self.covenant_name,
            "covenant_type": self.covenant_type,
            "threshold": None if self.threshold is None else dec_str(self.threshold),
            "contractual_ratio": None
            if self.contractual_ratio is None
            else dec_str(self.contractual_ratio),
            "contractual_ratio_display": None
            if self.contractual_ratio is None
            else dec_str(quantize_ratio(self.contractual_ratio)),
            "conservative_ratio": None
            if self.conservative_ratio is None
            else dec_str(self.conservative_ratio),
            "conservative_ratio_display": None
            if self.conservative_ratio is None
            else dec_str(quantize_ratio(self.conservative_ratio)),
            "contractual_verdict": self.contractual_verdict,
            "conservative_verdict": self.conservative_verdict,
            "distances": [d.as_dict() for d in self.distances],
        }


@dataclass
class RiskSummary:
    """Everything the risk panel shows, for one deal and one test quarter."""

    deal_id: str
    test_date: str
    aggressive_dependence: Decimal | None
    accepted_non_cash_share: Decimal | None
    covenants: list[CovenantRisk] = field(default_factory=list)
    drivers: list[Driver] = field(default_factory=list)
    prompt: str = ""
    prompt_code: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "deal_id": self.deal_id,
            "test_date": self.test_date,
            "aggressive_dependence": None
            if self.aggressive_dependence is None
            else dec_str(self.aggressive_dependence),
            "aggressive_dependence_display": None
            if self.aggressive_dependence is None
            else dec_str(quantize_percent(self.aggressive_dependence)),
            "accepted_non_cash_share": None
            if self.accepted_non_cash_share is None
            else dec_str(self.accepted_non_cash_share),
            "accepted_non_cash_share_display": None
            if self.accepted_non_cash_share is None
            else dec_str(quantize_percent(self.accepted_non_cash_share)),
            "covenants": [c.as_dict() for c in self.covenants],
            "drivers": [d.as_dict() for d in self.drivers],
            "prompt": self.prompt,
            "prompt_code": self.prompt_code,
        }


def _pct_text(value: Decimal) -> str:
    """A fraction as a percentage, for the sentence: ``0.0094`` -> ``0.94%``.

    Rendering only. The underlying fraction is carried through unrounded in
    ``aggressive_dependence``; this is what the sentence reads.
    """
    with exact():
        return dec_str((value * Decimal(100)).quantize(Decimal("0.01"))) + "%"


def _distance(result: CovenantResult, scenario: str) -> ScenarioDistance:
    decline: Decimal | None = None
    if (
        result.headroom_amount is not None
        and result.ebitda is not None
        and result.ebitda != 0
    ):
        with exact():
            decline = div(result.headroom_amount, result.ebitda)
    return ScenarioDistance(
        scenario=scenario,
        label=SCENARIO_LABELS[scenario],
        ebitda=result.ebitda,
        ratio=result.ratio,
        cushion=result.cushion,
        headroom_ebitda=result.headroom_amount,
        decline_to_breach=decline,
        verdict=result.verdict,
    )


def _drivers(run: RunResult) -> list[Driver]:
    """The clauses behind every fall in covenant EBITDA across the ladder.

    Contributions are summed per component across all three steps, so a clause
    removed at S2 and a clause removed at S3 both appear with the amount they
    cost. Only falls are reported: a component whose contribution *rises*
    between scenarios is a cap freeing room for it, which is an explanation of
    why a fall was smaller, not a driver of deterioration.
    """
    clause_of: dict[str, str | None] = {}
    for scenario in SCENARIO_IDS:
        result = run.ebitda.get(scenario)
        if result is None:
            continue
        for line in result.lines:
            clause_of.setdefault(line.key, line.clause)

    totals: dict[str, tuple[str, Decimal]] = {}
    for step in run.steps:
        for key, item, delta in step.contributions:
            if delta >= 0:
                continue
            seen_item, running = totals.get(key, (item, ZERO))
            with exact():
                totals[key] = (seen_item, running + delta)

    drivers = [
        Driver(component=key, item=item, clause=clause_of.get(key), delta=delta)
        for key, (item, delta) in totals.items()
    ]
    drivers.sort(key=lambda d: (d.delta, d.component))
    return drivers


def _label(driver: Driver) -> str:
    """How a driving clause is named in the sentence."""
    if driver.clause:
        return "clause " + driver.clause
    return driver.item.replace("_", " ")


def _prompt(
    run: RunResult,
    covenants: list[CovenantRisk],
    drivers: list[Driver],
) -> tuple[str, str]:
    """One neutral sentence, chosen by deterministic thresholds.

    Evidence only. The wording never advises an action; where one clause
    dominates it says the clause warrants closer review, which is a reading
    instruction rather than a recommendation.
    """
    primary = next(
        (c for c in covenants if c.covenant_type == "max_ratio"),
        covenants[0] if covenants else None,
    )
    if primary is None or primary.contractual_ratio is None:
        return (
            "The contractual test cannot be computed from public filings for this "
            "quarter. The missing inputs are listed on the audit trail, and no "
            "figure has been assumed to be zero.",
            "not_computable",
        )

    verdicts = {d.scenario: d.verdict for c in covenants for d in c.distances}
    worst_scenario = next(
        (s for s in SCENARIO_IDS if verdicts.get(s) == "BREACH"),
        None,
    )
    tight_scenario = next(
        (s for s in SCENARIO_IDS if verdicts.get(s) == "TIGHT"),
        None,
    )
    biggest = drivers[0] if drivers else None
    ratio_pair = ""
    if primary.conservative_ratio is not None:
        ratio_pair = (
            " Leverage is "
            + dec_str(quantize_ratio(primary.contractual_ratio))
            + "x on the agreement's own terms and "
            + dec_str(quantize_ratio(primary.conservative_ratio))
            + "x on conservative EBITDA."
        )

    if verdicts.get("S0") == "BREACH":
        return (
            "The covenant is in breach on the agreement's own terms." + ratio_pair,
            "contractual_breach",
        )

    if worst_scenario is not None:
        detail = (
            " The largest single driver is " + _label(biggest) + "." if biggest else ""
        )
        return (
            "The covenant passes on the agreement's own terms but breaches in "
            + worst_scenario
            + " ("
            + SCENARIO_LABELS[worst_scenario]
            + "), so compliance depends on add-backs."
            + ratio_pair
            + detail,
            "breach_without_addbacks",
        )

    if tight_scenario is not None:
        detail = (
            " " + _label(biggest).capitalize() + " warrants closer review."
            if biggest
            else ""
        )
        return (
            "The covenant passes on the agreement's own terms, but the cushion is "
            "inside the tight band in "
            + tight_scenario
            + " ("
            + SCENARIO_LABELS[tight_scenario]
            + ")."
            + ratio_pair
            + detail,
            "tight_without_addbacks",
        )

    dependence = run.aggressive_dependence
    if dependence is None:
        return (
            "Every scenario passes. The share of covenant EBITDA resting on "
            "aggressive add-backs could not be computed for this quarter."
            + ratio_pair,
            "dependence_unknown",
        )

    if dependence < IMMATERIAL_DEPENDENCE:
        return (
            "Aggressive adjustments contribute little to the cushion: removing "
            "every one of them accounts for "
            + _pct_text(dependence)
            + " of covenant EBITDA, and all four scenarios pass."
            + ratio_pair,
            "aggressive_immaterial",
        )

    if dependence < MATERIAL_DEPENDENCE:
        return (
            "Aggressive add-backs account for "
            + _pct_text(dependence)
            + " of covenant EBITDA. All four scenarios still pass."
            + ratio_pair,
            "aggressive_moderate",
        )

    detail = " " + _label(biggest).capitalize() + " warrants closer review." if biggest else ""
    return (
        "Aggressive add-backs account for "
        + _pct_text(dependence)
        + " of covenant EBITDA. Every scenario still passes, but a material part "
        "of the cushion rests on adjustments a lender would argue with."
        + ratio_pair
        + detail,
        "aggressive_material",
    )


def risk_summary(run: RunResult) -> RiskSummary:
    """Build the risk panel for one run. Adds no arithmetic of its own."""
    covenants: list[CovenantRisk] = []
    for covenant_id in run.covenant_ids():
        distances: list[ScenarioDistance] = []
        for scenario in SCENARIO_IDS:
            result = run.covenants.get(scenario, {}).get(covenant_id)
            if result is None:
                continue
            distances.append(_distance(result, scenario))
        contractual = run.covenants.get("S0", {}).get(covenant_id)
        conservative = run.covenants.get("S3", {}).get(covenant_id)
        if contractual is None:
            continue
        covenants.append(
            CovenantRisk(
                covenant_id=covenant_id,
                covenant_name=contractual.covenant_name,
                covenant_type=contractual.covenant_type,
                threshold=contractual.threshold,
                contractual_ratio=contractual.ratio,
                conservative_ratio=None if conservative is None else conservative.ratio,
                contractual_verdict=contractual.verdict,
                conservative_verdict="NOT_COMPUTABLE"
                if conservative is None
                else conservative.verdict,
                distances=distances,
            )
        )

    drivers = _drivers(run)
    prompt, code = _prompt(run, covenants, drivers)
    return RiskSummary(
        deal_id=run.deal_id,
        test_date=run.test_date.isoformat(),
        aggressive_dependence=run.aggressive_dependence,
        accepted_non_cash_share=run.accepted_non_cash_share,
        covenants=covenants,
        drivers=drivers,
        prompt=prompt,
        prompt_code=code,
    )
