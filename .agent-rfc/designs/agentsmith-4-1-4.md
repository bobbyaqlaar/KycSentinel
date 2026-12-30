---
status: active
scope:
  - requirements.txt
  - agents/_framework.py
  - .github/workflows/ci.yml
  - .github/workflows/cd-staging.yml
  - .github/workflows/agentsmith-gates.yml
  - .agenticframework/providers.json
---
# AgentSmith 4.1.4

## Problem

AgentSmith released **v4.1.4** on 2026-12-30 (commit `fa8de35`). The owner decided the same day to move every tenant to it.
What it asks of a tenant (AgentSmith `CHANGELOG.md`, the 4.1.x row's 4.1.4 clause): recalibrate every judge, because the
judge prompt changed; and expect that a suite which passed without a measurement may now fail or give no verdict.

`agentsmith sync` from a 4.1.4 install reports nothing stale here: the hooks it owns did not change. What still says
`v4.1.3` is this repository's own: the runtime pin, the CI framework checkout, two provider checkouts, the setup step
and an install hint. The golden judge (Gemini) answers 403, so `main` is red before this change; moving the pins does
not fix that. The judges move in their own commit, after this one, because 4.1.3 does not know the per-suite roles.

## Approach

Each ref moves to `v4.1.4` and nothing else changes in those files. Ports stay `^4`; `tenant.yaml` stays `4.1.x`.

## Invariants

- I1 — every AgentSmith release this repository runs is `v4.1.4`
  - oracle: `git grep -n '4\.1\.3'` lists only history and comments on what 4.1.3 introduced
  - cases: every tracked file, not the files edited
  - enforcement: `test/test_pin_satisfies_the_code.py` for the runtime pin; the rest is the grep in the review

## Pillars

- P1 applies — this record, `.agent-rfc/designs/agentsmith-4-1-4.md`, before the commit; the owner's word of 2026-12-30.
- P2 applies — no package added; only refs move.
- P3 n/a — no new execution path; CI steps change only the release they run.
- P4 applies — `pytest test/`, `demo.py all`, telemetry conformance and the security check against 4.1.4.
- P7 n/a — no stack-specific code changes.
- P8 n/a — no telemetry emitted or changed.
- P9 n/a — no orchestration change.
- P10 n/a — no model route changed; `models.yaml` is untouched by this change.
- P11 n/a — no untrusted content read.
- P12 applies — the provider checkout still reads `AGENTSMITH_READ_TOKEN` by name; no value is written.
- P13 applies — no check, threshold or exemption changes; `.agenticframework/process-gates.json` is untouched.
- P14 n/a — no fixture is generated from these files.
- P15 applies — `v4.1.4`'s stricter eval suites may turn a green suite red; that is a finding, named in the Problem section and `CHANGELOG.md` of AgentSmith.
- P16 n/a — no fallback or repair path.

## Deviations

none

## Dependencies

- AgentSmith `v4.1.3` to `v4.1.4`: `agentsmith-runtime` in `requirements.txt`, and the actions run from the provider checkout. No other package changes.

## Levers

- `grep-for-siblings` — every `4.1.3` in the tree is moved or is history.
- `run-the-gates-ci-lists` — the checks CI runs were run on this tree.
- `docs-match-behaviour` — comments that say what 4.1.3 introduced keep that number.
