---
status: active
scope:
  - .github/workflows/ci.yml
  - .github/workflows/agentsmith-gates.yml
  - .agenticframework/providers.json
  - .agenticframework/tenant.yaml
  - requirements.txt
  - scripts/telemetry_smoke.py
  - test/**
  - .env.example
---
# This repository's security, checked by the provider it declares (AgentSmith 2.3.0)

The owner asked on 2026-10-10 to move this repository onto AgentSmith's security contract
(`contract/security/v1`, released in 2.3.0).

## Problem

Measured on `main`, 2026-10-10:

- **CI runs the harness by path**: `python3 $AGENTSMITH_DIR/scripts/run-security-checks.py --mode ci
  --strict` from a checkout of AgentSmith — a framework script, not a declared command.
- **The verdict depends on how AgentSmith is installed.** The same strict run, this repository
  unchanged, failed SEC-AUDIT-001, SEC-RBAC-001, SEC-SSO-001 and SEC-CHANGE-001 from the installed
  package and passed them from CI's checkout: they test AgentSmith's portal and hooks, not this
  repository. Six more pass on AgentSmith's own library tests.
- **The posture graded is the step's environment**: the step sets `PROMPT_GUARD=default`,
  `MODERATION_HOOK=required` and `TOOL_ALLOWLIST_STRICT=1`; `tenant.yaml` declares the guard and the
  allowlist but not the moderation mode, so nothing checks that the two agree.
- **Nothing checks what the telemetry carries.** The redaction check AgentSmith offered scrubbed three
  strings with its own redactor; this repository's export through `configure_telemetry()` was never
  probed.

Asked of AgentSmith 2.3.0's provider against this repository as it stands, `check` fails exactly two
controls: SEC-PII-002 (no emitter declared) and SEC-MOD-001 (no moderation mode declared).

## Approach

- **Declare the port** in `.agenticframework/providers.json`: `security` → `agentsmith security`,
  contract 1, emitter `python3 scripts/telemetry_smoke.py` — the command the telemetry conformance
  step already runs.
- **The emitter plants the probes.** When `SECURITY_REDACTION_PROBES` is set, `telemetry_smoke.py`
  exports one span carrying `security.redaction.probe: true` with the probes in `input.value`,
  through the same `configure_telemetry()` providers and redaction the worker uses; otherwise it is
  unchanged.
- **Declare the moderation mode**: `moderation.mode: "required"` in `tenant.yaml`, beside the hook
  it requires — what the CI step's `MODERATION_HOOK=required` asserted, now a reviewed declaration
  the runtime reads too. `.env.example` stops setting `MODERATION_HOOK=optional`, which a copied
  `.env` would have used to override the declaration locally. A deployed worker, which sets no
  `MODERATION_HOOK`, now runs `required` by default rather than `optional`: with the hook declared
  and importable the classifier is the same, and an image where it fails to load refuses outputs
  instead of passing them unmoderated — the posture this repository's CI has asserted since
  2026-07-21.
- **CI asks the declared provider**: the strict harness step becomes `bash .githooks/process-gate
  security check --evidence-dir security-evidence`, with the evidence uploaded; its posture variables
  and `pip install jsonschema` go. The step runs after "Install deps", so the repository's own
  interpreter (`python3`) carries this repository's dependencies for its own control's suite and
  hook.
- **One release everywhere**: the framework checkout `ref: v2.3.0`, both setup references `@v2.3.0`,
  the runtime pin `@v2.3.0`, `framework.version: "2.3.x"`.
- **A test** holds the smoke script's probe span to the contract: marker, payload, and no span when
  nothing is asked.

**Deliberately not done:** the deployment's own posture (an environment variable can still override
`tenant.yaml` in a deployed worker — the runtime's documented precedence); the telemetry
conformance step, which stays as it is.

## Pillars

- P1 applies — `.agent-rfc/designs/security-contract.md` records the measured coupling and the two failing controls before the change.
- P2 n/a — no new module; one branch in the smoke script and declarations.
- P3 applies — `scripts/telemetry_smoke.py` exports the probe span through the worker's own providers, so the redaction checked is the redaction that ships.
- P4 applies — `test/test_telemetry_smoke_probes.py` pins the probe span to the contract; CI's security step runs the provider's check, closed on anything but a pass.
- P7 n/a — no application code changes.
- P8 applies — `scripts/telemetry_smoke.py` exports over OTLP exactly as before; the probe span is added only when the provider asks.
- P9 n/a — no orchestration.
- P10 n/a — no routing change.
- P11 n/a — the probes are the provider's fixed strings, exported, never acted on.
- P12 applies — `scripts/telemetry_smoke.py` handles no credential; the probes are not credentials, and the provider removes the collector credential for its loopback run.
- P13 applies — `.github/workflows/ci.yml` fails the step on anything but the provider's pass; the posture is the declared one, not the step's.
- P14 n/a — no fixtures.
- P15 applies — `.agenticframework/providers.json` and `tenant.yaml` now say what CI checks: the emitter and the moderation mode.
- P16 n/a — no new fallback.

## Deviations

none

## Dependencies

- `agentsmith-runtime` moves from `@v2.2.3` to `@v2.3.0`; nothing else changes.

## Levers

- `declared-vs-enforced` — the moderation mode CI asserted is declared where the runtime reads it.
- `implemented-not-invoked` — the redaction is checked on this repository's own export, not on a framework helper.
- `environment-parity` — the verdict no longer depends on how AgentSmith is installed.
