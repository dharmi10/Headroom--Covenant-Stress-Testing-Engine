"""The human fallback when a layout defeats the section locators.

The PRD is explicit that the fallback for an unreadable layout is a person
pasting the clause, never a second model call. These tests hold the two halves
of that promise: that a paste is placed back into the agreement at its real
offsets, so the spans drafted from it verify like any other; and that a paste
which cannot be placed exactly is refused rather than approximated.
"""

from __future__ import annotations

import pytest

from backend.agreement.locate import (
    MIN_PASTE_CHARS,
    ClauseRequired,
    LocationError,
    PasteNotFound,
    PastedClauseUnusable,
    defined_term_in,
    locate_pasted,
)
from backend.compiler.draft import compile_agreement
from backend.compiler.spans import verify_version
from tests.test_compiler import MINI, StubModel, _good_covenant, _good_ebitda

#: The same clauses as MINI, in a layout the locators cannot read: no
#: "Term means" definition for EBITDA and no financial covenant heading. This
#: is the situation the paste exists for.
UNREADABLE = (
    "6.10 Certain Matters.\n"
    "Covenant EBITDA shall be determined as Consolidated Net Income for such "
    "period plus (a) income tax expense; and (b) restructuring charges, "
    "provided that the amount added back under clause (b) shall not exceed "
    "$25,000,000.\n"
    "The Borrower will not permit the Total Leverage Ratio as at the last day "
    "of any fiscal quarter to exceed 4.00 to 1.00.\n"
)

CLAUSE_B = "restructuring charges, provided that the amount added back"


# -- placing a paste ---------------------------------------------------------


def test_a_pasted_clause_resolves_to_the_offsets_of_the_agreements_own_text():
    located = locate_pasted(MINI, CLAUSE_B, section="ebitda_definition")
    assert MINI[located.start : located.end] == CLAUSE_B


def test_a_paste_that_rewrapped_still_places_on_the_original_whitespace():
    # A clause copied out of a PDF or a browser arrives with different line
    # breaks. Only whitespace may differ, which is exactly what span
    # verification ignores, so a clause that places here drafts spans that
    # verify later.
    rewrapped = "restructuring charges,\n   provided that the\namount added back"
    located = locate_pasted(MINI, rewrapped, section="ebitda_definition")
    assert MINI[located.start : located.end] == CLAUSE_B


def test_a_paste_from_another_document_is_refused_rather_than_placed():
    with pytest.raises(PasteNotFound, match="does not appear in this agreement"):
        locate_pasted(
            MINI,
            "the Borrower shall maintain a Fixed Charge Coverage Ratio of 1.10 to 1.00",
            section="ebitda_definition",
        )


def test_a_paste_that_appears_twice_asks_for_more_context():
    with pytest.raises(PasteNotFound, match="more than once"):
        locate_pasted(MINI + MINI, CLAUSE_B, section="ebitda_definition")


def test_a_paste_too_short_to_place_is_refused():
    # A handful of characters would match in a hundred places in a real
    # agreement and the first match would be chosen arbitrarily.
    assert len("income tax expense") < MIN_PASTE_CHARS
    with pytest.raises(PasteNotFound, match="too short"):
        locate_pasted(MINI, "income tax expense", section="ebitda_definition")


def test_an_empty_paste_is_refused():
    with pytest.raises(PasteNotFound, match="empty"):
        locate_pasted(MINI, "   \n  ", section="ebitda_definition")


def test_an_unknown_section_name_is_a_programming_error_not_a_paste_error():
    with pytest.raises(ValueError, match="unknown pasteable section"):
        locate_pasted(MINI, "a" * 80, section="negative_covenants")


def test_a_pasted_definition_announces_its_own_term():
    assert defined_term_in('"Covenant EBITDA" means the net income') == "Covenant EBITDA"
    assert defined_term_in("Covenant EBITDA shall be determined as") is None


# -- what happens without a paste --------------------------------------------


def test_an_unreadable_layout_asks_for_the_ebitda_clause_by_name():
    client = StubModel([])
    with pytest.raises(ClauseRequired) as caught:
        compile_agreement(UNREADABLE, deal_id="mini", client=client)
    assert caught.value.section == "ebitda_definition"
    assert "Paste the covenant EBITDA definition" in str(caught.value)
    # The fallback is a human. Nothing was asked of the model.
    assert client.calls == []


def test_an_unreadable_covenant_section_asks_for_the_covenant_clause_by_name():
    # The EBITDA definition is readable here, so the compile gets as far as the
    # covenants before it needs the analyst.
    text = MINI.replace("6.10 Financial Covenants.\n", "")
    client = StubModel([_good_ebitda()])
    with pytest.raises(ClauseRequired) as caught:
        compile_agreement(text, deal_id="mini", client=client, ebitda_term="Covenant EBITDA")
    assert caught.value.section == "financial_covenants"
    assert "Paste the financial covenant section" in str(caught.value)


def test_every_paste_failure_is_a_location_error():
    # The API maps LocationError to "the request needs a clause from you", so a
    # new paste failure must not slip out as a 500.
    assert issubclass(ClauseRequired, LocationError)
    assert issubclass(PasteNotFound, LocationError)
    assert issubclass(PastedClauseUnusable, LocationError)


# -- compiling from a paste ---------------------------------------------------


def _pasted_scripts(text: str) -> list[dict]:
    """The scripted draft, with every span re-cited against ``text``."""

    def respan(quote: str) -> dict:
        index = text.index(quote)
        return {"start": index, "end": index + len(quote), "quote": quote}

    ebitda = _good_ebitda()
    ebitda["base"]["span"] = respan("Consolidated Net Income for such period")
    ebitda["components"][0]["span"] = respan("income tax expense")
    ebitda["components"][1]["span"] = respan("restructuring charges")
    ebitda["cap_pools"][0]["span"] = respan("shall not exceed $25,000,000")
    covenant = _good_covenant()
    covenant["items_span"] = respan("Total Leverage Ratio")
    covenant["net_of_cash"]["span"] = respan("Total Leverage Ratio")
    covenant["span"] = respan("to exceed 4.00 to 1.00")
    return [ebitda, covenant]


EBITDA_PASTE = (
    "Covenant EBITDA shall be determined as Consolidated Net Income for such "
    "period plus (a) income tax expense; and (b) restructuring charges, "
    "provided that the amount added back under clause (b) shall not exceed "
    "$25,000,000."
)
COVENANT_PASTE = (
    "The Borrower will not permit the Total Leverage Ratio as at the last day "
    "of any fiscal quarter to exceed 4.00 to 1.00."
)


def test_a_pasted_clause_compiles_and_every_span_still_verifies():
    client = StubModel(_pasted_scripts(UNREADABLE))
    result = compile_agreement(
        UNREADABLE,
        deal_id="mini",
        client=client,
        ebitda_clause=EBITDA_PASTE,
        covenant_clause=COVENANT_PASTE,
    )
    assert [c.item for c in result.version.ebitda.components] == [
        "income_tax_expense",
        "restructuring_charges",
    ]
    assert result.version.covenants[0].id == "max_total_leverage"
    # The point of placing the paste rather than trusting it: the offsets are
    # the agreement's, so the spans verify against the agreement.
    assert verify_version(result.version, UNREADABLE) == []


def test_the_pasted_excerpt_is_what_the_model_is_asked_about():
    client = StubModel(_pasted_scripts(UNREADABLE))
    compile_agreement(
        UNREADABLE,
        deal_id="mini",
        client=client,
        ebitda_clause=EBITDA_PASTE,
        covenant_clause=COVENANT_PASTE,
    )
    request = client.calls[0]["messages"][0]["content"]
    assert "offset " + str(UNREADABLE.index(EBITDA_PASTE)) in request


def test_a_paste_that_states_no_covenant_says_which_sentence_to_look_for():
    client = StubModel([_good_ebitda()])
    with pytest.raises(PastedClauseUnusable, match="states no maintenance covenant"):
        compile_agreement(
            MINI,
            deal_id="mini",
            client=client,
            ebitda_term="Covenant EBITDA",
            covenant_clause='"Consolidated Net Income" means the net income of the Borrower.',
        )


def test_a_paste_is_preferred_over_a_layout_the_locators_can_read():
    # Both could answer here. The analyst has read the document and the
    # patterns have not, so the human's answer is the one used.
    clause = '"Consolidated Net Income" means the net income of the Borrower.'
    located = locate_pasted(MINI, clause, section="ebitda_definition")
    assert MINI[located.start : located.end] == clause
    assert defined_term_in(located.text) == "Consolidated Net Income"
