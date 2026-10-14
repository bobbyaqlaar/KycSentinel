---
status: done
scope:
  - .github/workflows/ci.yml
  - .github/workflows/cd-staging.yml
  - .github/workflows/agentsmith-gates.yml
  - .github/actions/**
  - .githooks/process-gate
  - .agenticframework/providers.json
  - .agenticframework/tenant.yaml
  - requirements.txt
---
# No copy of AgentSmith (AgentSmith 3.0.0, vendoring retired)

AgentSmith 3.0.0 retires vendoring: a tenant holds no copy of AgentSmith and asks the providers
`providers.json` declares, through the pinned setup step in CI. This repository already asks the ports
for its gate, rules, evals, security and Ops records. It keeps one copy, and pins the release in
several places. The owner asked for the move on 2026-10-15.

## Problem

Measured on `main` (`e310611`), 2026-10-15, with `verify_system.py --governed` from AgentSmith 3.0.0:

- **One copy of AgentSmith's code: `.github/actions/gcp-auth/`.**
  - `cd-staging.yml` takes it by path (`uses: ./.github/actions/gcp-auth`).
  - `ci.yml` diffs it against the framework checkout on every build ("Vendored composite actions
    match the framework").
  - `gcp-auth-revendor.md` kept the copy because a composite action was then referenced by path in
    this repository. In 3.0.0 the provider serves its actions at a release tag, so a tenant need not
    copy them.
- **The launcher is 2.4.0's.** `agentsmith sync` (3.0.0) marks `.githooks/process-gate` stale.
- **Every pin says 2.4:**
  - `requirements.txt`'s `agentsmith-runtime` `@v2.4.0`;
  - `ci.yml`'s framework checkout `ref: v2.4.0`;
  - the setup step `@v2.4.0` in `agentsmith-gates.yml` and `providers.json`;
  - every port `"version": "^2"`;
  - `tenant.yaml`'s `framework.version: "2.4.x"`.

  `sync` does not rewrite a `providers.json` the repository edited, and this one declares its emitter
  and eval warnings.

## Approach

- **`gcp-auth` from the provider.** `cd-staging.yml` takes
  `uses: bobbyaqlaar/AgentSmith/.github/actions/gcp-auth@v3.0.0`, the same action at the release
  every other pin names. The copy goes, and so does `ci.yml`'s drift check, which only compared the
  copy with its source.
- **One release everywhere:**
  - `agentsmith-runtime` `@v3.0.0`;
  - the framework checkout `ref: v3.0.0`;
  - the setup step `@v3.0.0` in `agentsmith-gates.yml` and `providers.json`;
  - every port `"version": "^3"`;
  - `framework.version: "3.0.x"`;
  - the rule files re-rendered by the provider.

  `agentsmith sync` writes the 3.0.0 launcher, in a commit of its own as it prints it.
- **The runtime upgrade is a library upgrade.** It is checked by this repository's own tests in an
  environment built as CI builds it: Python 3.11, `requirements.txt` at `@v3.0.0`, and AgentSmith
  `v3.0.0` installed from a checkout. Between 2.4.0 and 3.0.0 the runtime changed:
  - the operator CLI (`cli`, `adopt`, `sync`);
  - the machine commands;
  - `upgrade`, removed.

  None of these is a module this repository imports.

**Not done, and why:** AgentSmith's other provisioning gaps (`.cursor/hooks.json`, `docs/DESIGN.md`,
`docs/REVIEW_LOG.md`, a `registry`) predate 3.0.0 and are not what this move changes.

## Pillars

- P1 applies — `.agent-rfc/designs/agentsmith-3.md` records the measured coupling before the change.
- P2 n/a — no application code; workflows, declarations, a dependency pin, and the deletion of a copy.
- P3 n/a — no traced code changes.
- P4 applies — `requirements.txt`'s runtime pin moves, and `test/` runs against it in CI's environment before the change is pushed.
- P7 n/a — no stack-specific rule changes.
- P8 n/a — no telemetry wiring changes.
- P9 n/a — no orchestration change.
- P10 n/a — no routing change.
- P11 n/a — no untrusted input.
- P12 applies — `.github/workflows/cd-staging.yml` passes the same GCP secrets by name to the provider's `gcp-auth`, taken at a release tag rather than from a copy here; no secret is committed.
- P13 applies — `.githooks/process-gate` no longer prefers a vendored gate; the gate is the declared provider's.
- P14 n/a — no fixture or baseline changes.
- P15 applies — `.github/workflows/ci.yml` loses a drift check whose subject no longer exists; nothing it guarded remains to drift.
- P16 applies — every pin names `v3.0.0`; reverting this pull request restores the copy and 2.4.0 together.

## Deviations

none

## Dependencies

none added — `agentsmith-runtime` is already a dependency; its pin moves to v3.0.0.

## Levers

- `implemented-not-invoked` — the drift check guarded a copy that no longer needs to exist.
- `declared-vs-enforced` — `providers.json` says `^3` and `@v3.0.0`, which is what CI installs.
- `single-source-of-truth` — `gcp-auth` exists once, in the provider, at the release this repository pins.
