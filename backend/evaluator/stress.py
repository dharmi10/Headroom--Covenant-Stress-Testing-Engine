"""A hypothetical operating stress, kept deliberately separate from S0-S3.

**This is not a fifth scenario.** The S0-S3 ladder asks a question about the
*contract*: what does covenant EBITDA come to when a class of add-back the
agreement permits is disallowed? Every rung is recalculated from the base term
up, through the cap engine, from the filed figures. Nothing is assumed.

This module asks a different question, about the *business*: what happens to the
covenant if the borrower simply earns less? It takes a scenario's covenant
EBITDA as computed and reduces it by 10%, 20% and 30%, holding net debt and
interest at the figures the filings report, then re-tests each covenant.

**What that arithmetic does and does not represent.** Reducing the final
covenant EBITDA figure is a sensitivity on the covenant *metric*. It is not a
restatement of the agreement, because it does not re-run the cap engine: a cap
written as a percentage of Consolidated EBITDA would itself shrink as EBITDA
fell, so the covenant EBITDA the agreement would actually produce in a 10%
downturn is not exactly 90% of today's. Modelling that properly would need a
view on which underlying items moved and by how much, which is a forecast.
Headroom does not forecast, so the stress is presented as what it is: a
mechanical sensitivity, clearly labelled, with the caveat attached.

**The break-even decline.** For a maximum leverage covenant the test fails when
``D > T * E``, so at ``E' = E(1 - d)`` the break-even ``d`` solves
``D = T * E(1 - d)``, giving ``d = 1 - D/(T * E)``. For a minimum coverage
covenant ``T * I = E(1 - d)`` gives ``d = 1 - T*I/E``. Both are the cushion, so
the break-even decline is computed here from the headroom amount - the
independent route - and ``tests/test_stress.py`` asserts it equals the cushion.
At exactly the break-even decline the covenant is *not* in breach: the test is
``D <= T * E``, satisfied with equality, and the cushion is exactly zero, which
reports TIGHT.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from backend.evaluator.covenant import CovenantResult, retest_at_ebitda
from backend.evaluator.money import ONE, dec_str, div, exact, quantize_percent, quantize_ratio
from backend.evaluator.run import RunResult
from backend.evaluator.vocabulary import SCENARIO_LABELS

#: The declines the stress reports. Percentages of a scenario's covenant
#: EBITDA, not of revenue or of any operating line.
DEFAULT_DECLINES: tuple[Decimal, ...] = (
    Decimal("0.10"),
    Decimal("0.20"),
    Decimal("0.30"),
)

#: Only the two ends of the ladder are stressed: the agreement's own terms, and
#: the terms a lender would accept. Stressing S1 and S2 as well would add rows
#: without adding a question.
STRESSED_SCENARIOS: tuple[str, ...] = ("S0", "S3")

#: Printed wherever the stress appears, so it is never read as a ladder rung.
CAVEAT = (
    "Hypothetical. Covenant EBITDA is reduced mechanically and net debt and "
    "interest are held at the reported figures. This is a sensitivity on the "
    "covenant metric, not a recalculation under the agreement: a cap measured "
    "as a percentage of EBITDA would itself shrink as EBITDA fell."
)


@dataclass
class StressPoint:
    """One covenant, one scenario, at one hypothetical decline."""

    decline: Decimal
    ebitda: Decimal | None
    ratio: Decimal | None
    cushion: Decimal | None
    headroom_ebitda: Decimal | None
    debt_capacity: Decimal | None
    verdict: str

    def as_dict(self) -> dict[str, object]:
        return {
            "decline": dec_str(self.decline),
            "decline_display": dec_str(quantize_percent(self.decline)),
            "ebitda": None if self.ebitda is None else dec_str(self.ebitda),
            "ratio": None if self.ratio is None else dec_str(self.ratio),
            "ratio_display": None if self.ratio is None else dec_str(quantize_ratio(self.ratio)),
            "cushion": None if self.cushion is None else dec_str(self.cushion),
            "cushion_display": None
            if self.cushion is None
            else dec_str(quantize_percent(self.cushion)),
            "headroom_ebitda": None
            if self.headroom_ebitda is None
            else dec_str(self.headroom_ebitda),
            "debt_capacity": None
            if self.debt_capacity is None
            else dec_str(self.debt_capacity),
            "verdict": self.verdict,
        }


@dataclass
class StressedCovenant:
    """One covenant under one scenario, across every decline."""

    scenario: str
    scenario_label: str
    covenant_id: str
    covenant_name: str | None
    covenant_type: str
    threshold: Decimal | None
    base_ebitda: Decimal | None
    base_ratio: Decimal | None
    base_cushion: Decimal | None
    base_verdict: str
    #: The decline at which this covenant stops passing its test. ``None`` when
    #: the scenario is not computable.
    breakeven_decline: Decimal | None
    points: list[StressPoint] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "scenario": self.scenario,
            "scenario_label": self.scenario_label,
            "covenant_id": self.covenant_id,
            "covenant_name": self.covenant_name,
            "covenant_type": self.covenant_type,
            "threshold": None if self.threshold is None else dec_str(self.threshold),
            "base_ebitda": None if self.base_ebitda is None else dec_str(self.base_ebitda),
            "base_ratio": None if self.base_ratio is None else dec_str(self.base_ratio),
            "base_ratio_display": None
            if self.base_ratio is None
            else dec_str(quantize_ratio(self.base_ratio)),
            "base_cushion": None if self.base_cushion is None else dec_str(self.base_cushion),
            "base_verdict": self.base_verdict,
            "breakeven_decline": None
            if self.breakeven_decline is None
            else dec_str(self.breakeven_decline),
            "breakeven_decline_display": None
            if self.breakeven_decline is None
            else dec_str(quantize_percent(self.breakeven_decline)),
            "points": [p.as_dict() for p in self.points],
        }


@dataclass
class OperatingStress:
    """The whole hypothetical stress for one run."""

    deal_id: str
    test_date: str
    declines: list[Decimal]
    caveat: str
    covenants: list[StressedCovenant] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "deal_id": self.deal_id,
            "test_date": self.test_date,
            "declines": [dec_str(d) for d in self.declines],
            "declines_display": [dec_str(quantize_percent(d)) for d in self.declines],
            "caveat": self.caveat,
            "covenants": [c.as_dict() for c in self.covenants],
        }


def operating_stress(
    run: RunResult,
    *,
    declines: tuple[Decimal, ...] = DEFAULT_DECLINES,
    scenarios: tuple[str, ...] = STRESSED_SCENARIOS,
    tight_band: Decimal | None = None,
) -> OperatingStress:
    """Reduce each scenario's covenant EBITDA and re-test every covenant."""
    band = run.tight_band if tight_band is None else tight_band
    rows: list[StressedCovenant] = []

    for scenario in scenarios:
        results = run.covenants.get(scenario, {})
        for covenant_id in run.covenant_ids():
            base = results.get(covenant_id)
            if base is None:
                continue

            breakeven: Decimal | None = None
            if (
                base.headroom_amount is not None
                and base.ebitda is not None
                and base.ebitda != 0
            ):
                with exact():
                    breakeven = div(base.headroom_amount, base.ebitda)

            points: list[StressPoint] = []
            for decline in declines:
                if base.ebitda is None or base.side.value is None or base.threshold is None:
                    points.append(
                        StressPoint(
                            decline=decline,
                            ebitda=None,
                            ratio=None,
                            cushion=None,
                            headroom_ebitda=None,
                            debt_capacity=None,
                            verdict="NOT_COMPUTABLE",
                        )
                    )
                    continue
                with exact():
                    stressed = base.ebitda * (ONE - decline)
                tested = retest_at_ebitda(
                    base,
                    stressed,
                    base.threshold,
                    base.side.value,
                    tight_band=band,
                )
                points.append(
                    StressPoint(
                        decline=decline,
                        ebitda=stressed,
                        ratio=tested.ratio,
                        cushion=tested.cushion,
                        headroom_ebitda=tested.headroom_amount,
                        debt_capacity=tested.debt_capacity,
                        verdict=tested.verdict,
                    )
                )

            rows.append(
                StressedCovenant(
                    scenario=scenario,
                    scenario_label=SCENARIO_LABELS[scenario],
                    covenant_id=covenant_id,
                    covenant_name=base.covenant_name,
                    covenant_type=base.covenant_type,
                    threshold=base.threshold,
                    base_ebitda=base.ebitda,
                    base_ratio=base.ratio,
                    base_cushion=base.cushion,
                    base_verdict=base.verdict,
                    breakeven_decline=breakeven,
                    points=points,
                )
            )

    return OperatingStress(
        deal_id=run.deal_id,
        test_date=run.test_date.isoformat(),
        declines=list(declines),
        caveat=CAVEAT,
        covenants=rows,
    )
