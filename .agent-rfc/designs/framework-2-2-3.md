---
status: done
scope:
  - .github/workflows/ci.yml
  - .github/workflows/agentsmith-gates.yml
  - .agenticframework/providers.json
  - requirements.txt
---
# Onto AgentSmith 2.2.3: the launcher reads this declaration as the contract it declares

## Problem

Measured on `main`, 2026-10-09: since the evals move (2026-10-07), `.githooks/process-gate
declared-contract` answered **1** for a declaration that says 3. AgentSmith's launcher up to 2.2.2
read the top-level `"contract"` by text, and the `no_verdict` map this repository's `evals` port
declares let that port's own `"contract": 1` through. So its commit and push events, and CI's `ci`
event, ran AgentSmith's gate script by path — still gated, but not through the provider the
declaration names. AgentSmith 2.2.3 reads the declaration by its structure.

## Approach

- The `agentsmith sync` commit before this one brings the 2.2.3 launcher; `declared-contract` now
  answers 3.
- **One release everywhere**: the framework checkout `ref: v2.2.3`, both setup references
  (`providers.json`, `agentsmith-gates.yml`) `@v2.2.3`, the runtime pin `@v2.2.3`. 2.2.3's other fix —
  the setup step can call a judge — does not touch this repository's evals, which install the
  framework from the checkout; it keeps the release one.
- No other change: the bars, the warnings and the eval steps stand.

## Pillars

- P1 applies — `.agent-rfc/designs/framework-2-2-3.md` records the misread contract, measured, before the pins move.
- P2 n/a — no code; pins only.
- P3 n/a — no traced code changes.
- P4 applies — `.github/workflows/ci.yml` and `agentsmith-gates.yml` run the same checks at 2.2.3; the launcher's reading is AgentSmith's tests'.
- P7 n/a — no application code.
- P8 n/a — no telemetry wiring.
- P9 n/a — no orchestration.
- P10 n/a — no routing change.
- P11 n/a — no untrusted input.
- P12 n/a — no credential handling changes.
- P13 applies — `.agenticframework/providers.json`'s declared gate contract 3 governs again, through the declared provider.
- P14 n/a — no fixtures.
- P15 applies — `.agenticframework/providers.json` and the launcher agree on the contract it states.
- P16 n/a — no new fallback.

## Deviations

none

## Dependencies

- `agentsmith-runtime` moves from `@v2.2.1` to `@v2.2.3`; nothing else changes.

## Levers

- `declared-vs-enforced` — the contract the declaration states is the one that governs.
- `environment-parity` — CI, the gates workflow and a deploy run the same release.
