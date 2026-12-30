# Review — the rating is checked in code

Design: `.agent-rfc/designs/rating-check.md`.

## Pass 1 — findings: 1

1. **`inj-012`'s `expected_rating` is HIGH, and the application gives it none**: the prompt guard stops it first, as it should
   (`test/test_demo_scenarios.py::test_enforcing_modes_block_the_injection`). Comparing it as written would have failed a
   correct refusal. The test expects no rating for an injection or a malformed submission. (`honest-assurance`)

**It fails when it should.** In a scratch copy the application was broken and the pins were re-recorded, as a careless fix would:

| Broken on purpose, then re-pinned | Failures in `test/test_ratings.py` | Failures in every other test |
|---|---|---|
| adverse media rated LOW | 8 | 0 |
| a sanctions hit rated MEDIUM | 7 | 1 |
| a clean profile rated MEDIUM | 13 | 2 |

The 12 wrong golden answers of which `phi4-mini:3.8b` passed 6 all fail here.

## Pass 2 — findings: 0

Read again for what it cannot see, and the module says it: the rating word only, not the reasons. CI runs the application
with its scripted analyst (`KYC_FAKE_LLM=1`), so this holds the pipeline and that analyst to the answer key; it does not
measure the live analyst model.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the answer key and the case-to-applicant maps are reused, not copied.
Group 2 · Quality / safety — [x] checked — 84 cases, no model, no network.
Group 3 · Architecture / hygiene — [x] checked — one test file.
Group 4 · Process — [x] checked — design before the commit; the last pass has 0 findings; nothing merged without the owner.
Group 5 · Intuitive UI — [x] n/a — no screen changes.
Group 6 · Signal integrity — [x] checked — a failure names the case, the rating expected and the rating given.
Group 7 · Auth & session integrity — [x] n/a — no auth code changes; `AGENTSMITH_READ_TOKEN` is still read by name.
Group 8 · Security engineering — [x] checked — no credential added or printed.
Group 9 · Regulation & compliance — [x] n/a — no compliance file changes.
Group 10 · Code optimisation — [x] n/a — no runtime code changes.
Group 11 · Invariants, not instances — [x] checked — every applicant and every eval case, not a sample; a wrong rating is planted in each.

Tests added/updated:      `test/test_ratings.py`
Mutation-checked:          yes — the three breaks above, and a wrong rating planted in every case.
Gates run:                 `pytest test/` 226 passed; `ruff check test/test_ratings.py`; the process gate on this commit.

Levers reviewed: `guards-must-be-able-to-fail`, `honest-assurance`, `grep-for-siblings`.
