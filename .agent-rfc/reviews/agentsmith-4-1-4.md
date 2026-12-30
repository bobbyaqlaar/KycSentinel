# Review — AgentSmith 4.1.4

Design: `.agent-rfc/designs/agentsmith-4-1-4.md`.

## Pass 1 — findings: 0

- **Every pin moved:** the runtime, the CI framework checkout, two provider checkouts, `gate.setup` and the install hint say
  `v4.1.4`. What still says 4.1.3 is history, two comments on what 4.1.3 introduced, a comment in `.dockerignore`, and
  `scaffold.json` (the release whose sync last wrote the hooks, which 4.1.4 reports as current).
- **Checked against the package the pin installs** (a fresh Python 3.11 environment from `requirements.txt`, runtime 4.1.4):
  `pytest test/` passes, `demo.py all` fires every control, telemetry conformance is 10 of 10, the security check passes.
- **What this does not fix:** the golden suite's judge (Gemini) answers 403. That is the next change's work.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one release at every pin.
Group 2 · Quality / safety — [x] checked — the whole offline suite against the pinned package.
Group 3 · Architecture / hygiene — [x] checked — no package added.
Group 4 · Process — [x] checked — design before the commit; the last pass has 0 findings; nothing merged without the owner.
Group 5 · Intuitive UI — [x] n/a — no screen changes.
Group 6 · Signal integrity — [x] checked — the red golden step is named, not hidden.
Group 7 · Auth & session integrity — [x] n/a — no auth code changes; `AGENTSMITH_READ_TOKEN` is still read by name.
Group 8 · Security engineering — [x] checked — no credential added or printed.
Group 9 · Regulation & compliance — [x] n/a — no compliance file changes.
Group 10 · Code optimisation — [x] n/a — no runtime code changes.
Group 11 · Invariants, not instances — [x] checked — I1's grep over every tracked file.

Tests added/updated:      none — `test/test_pin_satisfies_the_code.py` covers the runtime pin.
Mutation-checked:          n/a — refs only.
Gates run:                 `pytest test/`, `demo.py all`, telemetry conformance, security check, the process gate on this commit.

Levers reviewed: `grep-for-siblings`, `run-the-gates-ci-lists`, `docs-match-behaviour`.
