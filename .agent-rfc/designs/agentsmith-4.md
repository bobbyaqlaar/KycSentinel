---
status: active
scope:
  - agents/**
  - workflows/**
  - test/**
  - scripts/**
  - worker.py
  - pipeline.py
  - demo.py
  - resolve_hitl.py
  - trigger_workflow.py
  - models.yaml
  - requirements.txt
  - .github/workflows/ci.yml
  - .github/workflows/cd-staging.yml
  - .github/workflows/agentsmith-gates.yml
  - .agenticframework/providers.json
  - .agenticframework/tenant.yaml
---
# The library imports as `agentsmith` (AgentSmith 4.0.0)

AgentSmith 4.0.0 renames the package: `from runtime.X` becomes `from agentsmith.X`, with no shim. The owner
asked for the rename on 2026-11-03, and for this repository to move with the release.

## Problem

This repository imports the library in `worker.py`, `pipeline.py`, `demo.py`, `resolve_hitl.py`,
`trigger_workflow.py`, `agents/`, `workflows/`, `scripts/telemetry_smoke.py` and `test/`. Those imports fail on
4.0.0, so it stays on 3.0.0 until they move. Every pin says 3:

- `requirements.txt`'s `agentsmith-runtime` `@v3.0.0`;
- `ci.yml`'s framework checkout `ref: v3.0.0`;
- the setup step `@v3.0.0` in `agentsmith-gates.yml` and `providers.json`;
- `gcp-auth@v3.0.0` in `cd-staging.yml`;
- every port `"version": "^3"`;
- `tenant.yaml`'s `framework.version: "3.0.x"`.

`agentsmith sync` went first, as its own commit: the launcher and `scaffold.json`. It leaves `providers.json`
and the gates workflow alone, because this repository edited them.

This repository does not hold `agentsmith-sync.yml`, so the one non-import break in 4.0.0's notes does not reach it.

## Approach

- **Imports and pointers move.** `from runtime.X`, and any `runtime/X` or `runtime.X` a reader would follow, name
  `agentsmith`. `agents/_framework.py` looks for an `agentsmith` directory and module, since that bootstrap is
  how a script finds the library.
- **`test/test_pin_satisfies_the_code.py` reads the new paths,** so it still proves the code runs against the pin. A tag
  it cannot parse now fails with the real error, rather than reporting every name missing.
- **What stays:** prose saying "the runtime", the distribution name `agentsmith-runtime`, and sentences about the
  past: that test's docstring, `worker.py`'s old path inserts and `Dockerfile`'s history.
- **One release everywhere:** every pin above says 4.0.0, and every port `^4`.

## Pillars

- P1 applies — `.agent-rfc/designs/agentsmith-4.md` records what the rename reaches before the change.
- P2 n/a — no new structure; a package name and pins.
- P3 applies — `agents/gateway.py` and `pipeline.py` keep the same spans; only the module's name changes, and `test/test_tracing.py` runs against the release.
- P4 applies — `test/` runs in an environment built from `requirements.txt`, so it exercises the package the pin installs; `test/test_pin_satisfies_the_code.py` reads the new paths.
- P7 n/a — no stack-specific rule changes.
- P8 n/a — the OpenTelemetry scope `agentsmith.runtime` is unchanged upstream; no telemetry wiring changes.
- P9 n/a — no orchestration change.
- P10 n/a — no routing change; `models.yaml` changes only in a comment.
- P11 n/a — no change to how untrusted input is handled; the guardrails are the same modules under the new name.
- P12 applies — `.github/workflows/cd-staging.yml` passes the same GCP secrets by name to the provider's `gcp-auth` at the new tag.
- P13 applies — `.github/workflows/agentsmith-gates.yml` runs the gate from the pinned 4.0.0 setup step.
- P14 n/a — no fixture or baseline changes.
- P15 applies — a stale import fails with `ModuleNotFoundError`, and `test/test_pin_satisfies_the_code.py` fails if its scan finds too few imports.
- P16 applies — every pin names `v4.0.0`; reverting this pull request restores 3.0.0 and the old imports together.

## Deviations

none

## Dependencies

none added — `agentsmith-runtime` is already a dependency; its pin moves to v4.0.0.

## Levers

- `declared-vs-enforced` — `providers.json` says `^4` and `@v4.0.0`, which is what CI installs.
- `single-source-of-truth` — one release at every pin.
- `test-the-contract` — the suite runs against the package the pin installs, not a checkout.
