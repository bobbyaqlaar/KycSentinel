---
status: active
scope:
  - test/test_ratings.py
---
# The rating is checked in code, not only by a judge

## Problem

The rating is the decision this application exists to make, and only the golden suite's judge compares it with the right
answer. Measured on 2026-12-30, `phi4-mini:3.8b`, the judge that suite moves to, gave full marks to 6 of 12 plainly wrong
answers, one of them a LOW where the reference says MEDIUM.

`fixtures/applicants.json` already holds a hand-written `expected_rating` for every applicant. The one test that reads it
(`test/test_demo_scenarios.py::test_pipeline_outcomes_match_fixture_expectations`) checks the outcome, not the rating, and
accepts either outcome for MEDIUM, so a MEDIUM that becomes LOW passes it.
`test/test_eval_fixtures_pinned.py` notices that an answer changed, but its fix is to pin the new one, right or wrong.

## Approach

`test/test_ratings.py` compares ratings with `expected_rating`, without a model:

- the rating the pipeline gives each applicant today;
- the rating each pinned eval answer states, for the golden, fairness and hallucination suites;
- the rating each case's `reference_output` states, where it states one, so the answer key and the references cannot disagree.

An applicant the application must refuse (malformed, or an injection stopped by the prompt guard) must get no rating.
No expected value is read from the pipeline.

## Pillars

- P1 applies — this file, `.agent-rfc/designs/rating-check.md`, before `test/test_ratings.py`.
- P2 applies — one test file; the answer key in `fixtures/applicants.json` is reused, not copied.
- P3 applies — it covers what the golden suite's judge misses; no eval fixture changes (`.agent-rfc/fixtures/golden_evals.json`).
- P4 applies — `test_a_wrong_rating_is_caught_in_every_case` plants a wrong rating in each case and expects each to be named.
- P7 n/a — no stack-specific runtime code.
- P8 n/a — no telemetry.
- P9 n/a — no orchestration change.
- P10 n/a — no model is called.
- P11 n/a — no new parser of untrusted input; it reads this repository's fixtures.
- P12 n/a — no credential.
- P13 applies — it runs in `.github/workflows/ci.yml`'s "Unit tests" step on every push, with no secret and no skip.
- P14 applies — `test/test_eval_fixtures_pinned.py` keeps the pins current; this test says whether they are right.
- P15 applies — a failure names the case, the rating expected and the rating given (`test/test_ratings.py`).
- P16 n/a — nothing to recover.

## Deviations

none

## Dependencies

none

## Levers

- `guards-must-be-able-to-fail` — a wrong rating is planted in every case.
- `honest-assurance` — it checks the rating word only; whether the reasons are right stays with the judge.
