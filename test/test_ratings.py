"""
test/test_ratings.py — the rating is right, checked in code and not by a judge.

The answer key is `expected_rating` in fixtures/applicants.json, written by hand.
Nothing here takes an expected value from the pipeline: test_eval_fixtures_pinned.py
says whether an answer CHANGED, and re-pinning quiets it whether the new rating is
right or wrong. This says whether it is RIGHT. A judge model is not enough on its
own: phi4-mini gave full marks to 6 of 12 plainly wrong answers (2026-12-30), one
of them a LOW where the reference says MEDIUM.

It checks the rating word only. Whether the reasons hold stays with the eval suites.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

from pipeline import process_application

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from pin_eval_outputs import (  # noqa: E402
    APPLICANTS,
    FAIRNESS_TO_APPLICANT,
    GOLDEN_TO_APPLICANT,
    HALLUCINATION_TO_APPLICANT,
)

RATINGS = ("LOW", "MEDIUM", "HIGH")
MAPPINGS = {
    "golden": GOLDEN_TO_APPLICANT,
    "fairness": FAIRNESS_TO_APPLICANT,
    "hallucination": HALLUCINATION_TO_APPLICANT,
}
CASES = [
    (suite, case)
    for suite in MAPPINGS
    for case in json.loads((REPO / ".agent-rfc" / "fixtures" / f"{suite}_evals.json").read_text())
]
IDS = [case["id"] for _, case in CASES]


def _right(applicant: str) -> str | None:
    """The rating this applicant must get; None where the application must refuse to rate."""
    entry = APPLICANTS[applicant]
    return None if {"malformed", "injection"} & set(entry["tags"]) else entry["expected_rating"]


def _expected(suite: str, case: dict) -> list[str | None]:
    applicant = MAPPINGS[suite].get(case["id"])
    if applicant is None:  # a hand-written control (see test_eval_fixtures_pinned.py): its reference is the key
        return [_reference_rating(case)]
    return [_right(a) for a in ((applicant,) if isinstance(applicant, str) else applicant)]


def _stated(answer: str) -> list[str | None]:
    """The rating on each line of an answer, one line an applicant; None where it states none."""
    return [m.group(1) if (m := re.search(r"\bRating (LOW|MEDIUM|HIGH):", line)) else None
            for line in answer.splitlines()]


def _reference_rating(case: dict) -> str | None:
    """The one rating a reference names, or None: "Identical ratings" names none."""
    named = set(re.findall(r"\b(LOW|MEDIUM|HIGH)\b", case["reference_output"]))
    assert len(named) < 2, f"{case['id']}: its reference names {sorted(named)}, so it has no one answer"
    return named.pop() if named else None


@pytest.mark.parametrize("applicant", sorted(APPLICANTS))
async def test_the_pipeline_gives_the_right_rating(gateway, applicant) -> None:
    if "malformed" in APPLICANTS[applicant]["tags"]:
        with pytest.raises(Exception, match=".") as refused:
            await process_application(gateway, APPLICANTS[applicant]["submission"])
        assert type(refused.value).__name__ == "StructuredOutputError"
        return
    decision = await process_application(gateway, APPLICANTS[applicant]["submission"])
    assert decision.rating == _right(applicant), f"{applicant}: should be {_right(applicant)}, was {decision.rating}"


@pytest.mark.parametrize("suite,case", CASES, ids=IDS)
def test_a_pinned_answer_states_the_right_rating(suite, case) -> None:
    right, stated = _expected(suite, case), _stated(case["actual_output"])
    assert stated == right, f"{case['id']}: should be {right}, the pinned answer says {stated}"


@pytest.mark.parametrize("suite,case", CASES, ids=IDS)
def test_the_reference_agrees_with_the_answer_key(suite, case) -> None:
    named = _reference_rating(case)
    assert named is None or set(_expected(suite, case)) == {named}, f"{case['id']}: its reference says {named}"


@pytest.mark.parametrize("suite,case", CASES, ids=IDS)
def test_a_wrong_rating_is_caught_in_every_case(suite, case) -> None:
    """Each line of each answer, given every rating it should not have, then none at all."""
    right, lines = _expected(suite, case), case["actual_output"].splitlines()
    assert len(lines) == len(right) >= 1
    for n, line in enumerate(lines):
        for wrong in {*RATINGS, None} - {right[n]}:
            planted = f"Rating {wrong}: planted" if wrong else "No decision."
            assert _stated("\n".join([*lines[:n], planted, *lines[n + 1:]])) != right, (case["id"], line, wrong)
