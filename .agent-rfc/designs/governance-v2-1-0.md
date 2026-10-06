---
status: done
scope:
  - .github/workflows/agentsmith-gates.yml
  - .github/workflows/ci.yml
  - requirements.txt
  - .agenticframework/tenant.yaml
  - .githooks/chain
  - .githooks/pre-commit
  - pipeline.py
  - workflows/activities.py
  - scripts/telemetry_smoke.py
  - test/**
---
# Onto AgentSmith 2.1.0's contracts: the gate by its provider, telemetry that leaves the process

AgentSmith v2.1.0 (2026-10-05) publishes the governance contracts; this repository moves onto the
two that apply to it today — the gate (C1/C2) and telemetry (C5). The `agentsmith sync` commit
before this one moved the hooks and the declaration (gate contract 3, a `rules` port, `"provider"`
documents); this change does the rest.

## Problem

Measured on 2026-10-06:

- **CI runs the gate by path from an unpinned framework.** `ci.yml`'s "Process gates" job checks
  out `bobbyaqlaar/AgentSmith` at no ref — whatever `main` is that minute — and runs
  `scripts/process_gate.py` from it. The other job checks the framework out the same way for the
  security harness, the evals and the runtime install.
- **No span has ever left the process.** The runtime package brings no OpenTelemetry, and this
  repository never asked for it: `worker.py` calls `configure_telemetry()`, which no-ops without the
  SDK. `test/test_tracing.py` is skipped for the same reason — it is the suite's "1 skipped", in CI
  as locally, so the check of this repository's spans has never run.
- **Spans carry no run, and the production path carries no identity at all.** `pipeline.py` binds
  the tenant but no `run.id`; `workflows/activities.py` — what Temporal runs — binds nothing, so a
  production span has neither role nor run. With OpenTelemetry installed, AgentSmith's telemetry
  conformance passes the demo's 50 spans only because none is inside a run, so the identity check
  judges nothing.
- **The pin is v1.3.0** (`requirements.txt`) and `tenant.yaml` says `1.3.x`; this repository's 133
  tests pass against the v2.1.0 runtime unchanged.
- `.githooks/chain` and `.githooks/pre-commit` are armed here and uncommitted: an earlier sync wrote
  them and the 2.1.0 sync's manifest does not vouch for them (they already matched). Byte-identical
  to v2.1.0's.

## Approach

- **CI asks the declared provider.** `.github/workflows/agentsmith-gates.yml` is AgentSmith's
  template with the setup step `bobbyaqlaar/AgentSmith/.github/actions/setup-agentsmith@v2.1.0` —
  the one `providers.json` names: the gate's `ci` event, then the rules check. Its job keeps the
  name "Process gates (design + review)". `ci.yml`'s own process-gates job goes.
- **The remaining framework checkout is pinned** to `ref: v2.1.0`. The security harness and the
  evals still run framework scripts by path until AgentSmith's evals and security contracts (C6, C7)
  replace them; pinned, the same commit runs them on every build.
- **The pin moves to v2.1.0**; `tenant.yaml` says `2.1.x`.
- **OpenTelemetry is this repository's dependency** — `opentelemetry-sdk` and the OTLP/HTTP exporter
  in `requirements.txt`, in the ranges AgentSmith's own requirements use. Emitting is the tenant's
  choice under the telemetry contract; the runtime library stays optional about it.
- **Every span names its run.** `process_application` takes an optional `run_id` and binds it with
  the tenant (a new id per call when none is given); each Temporal activity binds its role, the
  tenant and the workflow's run id (`activity.info().workflow_run_id`) and opens a step span, as
  `pipeline.py` does in process.
- **The contract is checked here, in CI.** `scripts/telemetry_smoke.py` installs the providers the
  way `worker.py` does, runs the offline F-scenarios and flushes; CI runs
  `agentsmith conformance --port telemetry --emitter "python3 scripts/telemetry_smoke.py"`. Nothing
  is sent anywhere — the receiver is local to the job.
- The two uncommitted hooks are committed as they are.

**Deliberately not done:** the security harness and evals off framework paths (C6, C7); declaring a
pillar registry — this repository's gate config has no `registry` and is judged by the rules it
adopted, a decision of its own.

## Pillars

- P1 applies — `.agent-rfc/designs/governance-v2-1-0.md` records the measurements and the plan before the code changes.
- P2 applies — `.github/workflows/agentsmith-gates.yml` is AgentSmith's template, copied with its setup reference filled; no new code path beyond binding identity and one smoke script.
- P3 applies — `workflows/activities.py` binds role, tenant and run for every activity, and `pipeline.py` binds a run, so every span carries tenant.id, agent.role and run.id; `test/test_tracing.py` now runs.
- P4 applies — `test/test_tracing.py` (no longer skipped) and new tests that a pipeline run and an activity carry run.id; AgentSmith's telemetry conformance runs in CI against the smoke script.
- P7 applies — `requirements.txt`: Pydantic V2 and async handlers are unchanged; the activities stay async.
- P8 applies — `requirements.txt` adds OpenTelemetry; `worker.py` still resolves the endpoint through the runtime's `configure_telemetry`, from the standard `OTEL_EXPORTER_OTLP_*` variables.
- P9 applies — `workflows/activities.py` still runs under Temporal; only identity binding is added.
- P10 n/a — no change to model routing.
- P11 n/a — no new untrusted input.
- P12 applies — `.github/workflows/agentsmith-gates.yml` reads the portal URL and token by secret name only, as the template does; the pinned checkout keeps `AGENTSMITH_READ_TOKEN` by name.
- P13 applies — `.github/workflows/agentsmith-gates.yml` replaces the gate job with one asking the declared provider at a pinned release; no check is removed — the gate still runs, now with the rules check after it.
- P14 n/a — no fixture or baseline changes.
- P15 applies — `test/test_tracing.py` stops being a skip that reads as a pass; the conformance step fails when nothing is exported.
- P16 applies — `workflows/activities.py`: binding is fail-open in the runtime, so an activity never fails on identity.

## Deviations

none

## Dependencies

- `opentelemetry-sdk>=1.20,<2.0` and `opentelemetry-exporter-otlp-proto-http>=1.20,<2.0`, direct
  (1.45.0 resolved, 2026-10-06). Transitively, as resolved: `opentelemetry-api`,
  `opentelemetry-semantic-conventions`, `opentelemetry-proto`, `opentelemetry-exporter-otlp-proto-common`,
  `opentelemetry-exporter-otlp-common`, `opentelemetry-exporter-http-transport`, `googleapis-common-protos`,
  `protobuf`, `typing-extensions`.
- `agentsmith-runtime` moves from `@v1.3.0` to `@v2.1.0`.

## Levers

- `declared-vs-enforced` — the gate CI runs is the provider the declaration names, at the release it pins.
- `test-that-cannot-fail` — the tracing test that always skipped now runs.
- `implemented-not-invoked` — `configure_telemetry` was called and could not export; now it can, and a check says so.
- `environment-parity` — CI and a deploy run the same pinned framework release.
