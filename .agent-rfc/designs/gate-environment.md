---
status: active
scope:
  - .github/workflows/ci.yml
  - .githooks/process-gate
---
# The process gate runs in the environment it needs

## Problem

Since AgentSmith's governance slice G1 (2026-09-16), `scripts/process_gate.py` needs Python 3.11+
with pydantic and opentelemetry: it holds itself to pillars 3 and 7. Without them it prints
"process gate cannot run here" and exits 3.

This repo runs the gate in two places, and neither provides that environment:

- **CI** — the `process-gates` job in `.github/workflows/ci.yml` checks out AgentSmith's `main`
  and runs the gate with the runner's bare `python3`, which has no pydantic. The job runs on
  push and pull request only, so the scheduled runs since G1 stayed green and hid it; the next
  push fails.
- **Locally** — `.githooks/process-gate` is a copy of AgentSmith's launcher from before G1. It
  runs `python3` from `PATH`, not the framework environment, so the commit gate works only
  where that `python3` happens to have pydantic, and says nothing useful where it does not.

Reproduced 2026-09-18: the gate under a Python without pydantic exits with "cannot run here".

## Approach

- **CI:** in the `process-gates` job, set up Python 3.11 (the version the `test` job uses) and
  install `scripts/requirements-gate.txt` from the framework checkout before running the gate —
  the list that travels with the gate, so the job installs exactly what the checked-out gate
  imports. This is what AgentSmith's own Self-Test does.
- **Locally:** re-copy `.githooks/process-gate` from AgentSmith, verbatim, as the adoption design
  says it is. The current launcher tries `$AGENTSMITH_PYTHON`, `$AGENTSMITH_DIR/.venv`,
  `~/.agent-framework/.venv` and this repo's `.venv` in turn, moves on when one exits 3, and names
  what it tried when none can run the gate.

Not changed: `.githooks/commit-msg` (identical to AgentSmith's) and `.claude/settings.json`
(AgentSmith's newer hooks — the shell pre-check and the `--ide` adapters — are a separate
adoption, not a fix).

## Pillars

- P1 applies — this note precedes the change: `.agent-rfc/designs/gate-environment.md`.
- P2 applies — no dependency is added to this repo: the CI job installs the framework's own `scripts/requirements-gate.txt`, pinned by ranges there.
- P3 n/a — no runtime path changes; the gate's own spans are unchanged.
- P4 applies — verified by running the gate under an interpreter without pydantic (fails) and with the framework environment (passes), and by the push itself, whose `process-gates` job is the test of `.github/workflows/ci.yml`.
- P7 n/a — no application code.
- P8 n/a — no telemetry wiring.
- P9 n/a — no orchestration.
- P10 n/a — no model calls.
- P11 n/a — no untrusted input.
- P12 applies — the job adds no secret; the framework checkout keeps `AGENTSMITH_READ_TOKEN` as it was.
- P13 applies — the gate was not running at all on push; this restores it rather than weakening anything.
- P14 applies — the launcher is a verbatim copy of AgentSmith's `.githooks/process-gate`, so the two are byte-identical after this change.
- P15 applies — "the gate failed" and "the gate could not run" are different messages; the new launcher names the interpreters it tried.
- P16 applies — when no interpreter can run the gate, commit-msg blocks and CI fails, naming the fix.

## Deviations

none

## Dependencies

None added to this repo. The CI job installs `pydantic`, `opentelemetry-sdk` and
`opentelemetry-exporter-otlp-proto-http` from AgentSmith's `scripts/requirements-gate.txt`, into
the job's own Python only.

## Levers

- `environment-parity` — CI and a developer's machine run the gate with the same dependencies, from the same list.
- `failure-mode-visibility` — the scheduled runs were green while the push path was broken; the push is where this is proven.
- `run-the-gates-ci-lists` — the fix is verified by running the gate the way the job runs it.
- `pin-unremovable-duplicates` — the launcher is a copy that cannot be removed; it is re-copied byte for byte.
