---
status: done
scope:
  - .github/workflows/ci.yml
  - .github/workflows/agentsmith-gates.yml
  - .agenticframework/providers.json
  - .agenticframework/tenant.yaml
  - requirements.txt
---
# The evals by their declared provider (AgentSmith 2.2.1, contract/evals/v1)

AgentSmith v2.2.0 (2026-10-07) publishes the evals contract: a tenant's datasets, judged by the
provider it declares, answered with a scorecard; v2.2.1 (the same day) fixes its dataset schemas
after this repository's hallucination cases — `retrieved_context` as `{id, text}` documents — were
refused whole by 2.2.0. The `agentsmith sync` commit before this one moved the launcher
(`process-gate evals run`) and the declaration (an `evals` port). This change moves CI, at 2.2.1.

## Problem

Measured on `main`, 2026-10-07:

- **CI runs the judge by path.** `ci.yml`'s four eval steps run
  `python3 $AGENTSMITH_DIR/scripts/run-evals.py` from a framework checkout pinned to v2.1.0.
- **A suite that was not judged reads green, by default and unrecorded.** `run-evals.py` exits 0 on
  NO VERDICT (the free-tier judge's 20-calls-a-day quota runs out on the second push of a day) and
  on a missing credential (`--skip-without-judge-credentials`). The exception this repository lives
  with is real, but it is written nowhere a reviewer would see it change.
- **The setup pin disagrees with the declaration.** The sync moved `providers.json`'s gate `setup`
  to `@v2.2.0`; `agentsmith-gates.yml` — copied under this repository's own design, so the sync
  leaves it alone — still runs `@v2.1.0`. The runtime pin and `tenant.yaml` say 2.1.
- Every judged case already carries its `actual_output` (12 golden, 4 fairness, 7 hallucination;
  `scripts/pin_eval_outputs.py`), so nothing here is ungradable under the contract.

## Approach

- **CI asks the declared provider.** Each eval step runs
  `bash .githooks/process-gate evals run --suite <suite>`. The launcher asks `agentsmith evals`,
  answered by the pinned framework the job already installs (`pip install -e "$AGENTSMITH_DIR"`),
  and maps the scorecard: only `pass` passes. Schedules, the docs-only skip, the credential
  pass-through and `EVAL_RPM=12` (part of the calibration) are unchanged.
- **The exception is declared.** `providers.json`'s `evals` port names `no_verdict: warn` for
  golden, fairness and hallucination — the suites the free-tier judge grades. A judge that did not
  answer becomes a warning annotation saying the suite proves nothing on that commit, as it is
  today, but by a reviewed declaration in an always-governed file. `not_gradable` and `fail` are
  red; adversarial declares no exception.
- **The bars do not move.** They stay on the `judge` role in `models.yaml` (0.95 golden, 0.95
  fairness, 0.75 hallucination), which the contract reads as this repository's declaration;
  measured 2026-10-07 against the provider at v2.2.1, with the hallucination ceiling at its 0.05
  default. No bar is set in CI or the environment.
- **Adversarial judges this repository's 9 cases.** The contract judges a tenant's data only, so
  AgentSmith's 7 base attacks no longer join this step; the security harness's SEC-ADV-001, strict
  in the same job, still scores both.
- **One release everywhere**: the framework checkout `ref: v2.2.1`, the gates workflow's and the
  declaration's setup step `@v2.2.1`, the runtime pin `@v2.2.1`, `tenant.yaml` `2.2.x`. The upload step keeps every suite's
  result file.

**Deliberately not done:** declaring `extends.evals` — the bars already live with the judge they were
calibrated against; and a 2.1.0 install on a working machine would refuse the config.

## Pillars

- P1 applies — `.agent-rfc/designs/evals-contract.md` records the measurements and the plan; the owner directed moving KYC's evals onto the contract on 2026-10-07.
- P2 applies — `.github/workflows/ci.yml` calls the launcher the sync wrote; no new code.
- P3 applies — `.github/workflows/ci.yml`'s eval steps run the provider, which wraps each run in a `gate.evals_run` span with the suite and verdict.
- P4 applies — `.github/workflows/ci.yml` fails a suite on `fail` and `not_gradable`, where `run-evals.py`'s skip read as a pass; every judged case carries its output, checked 2026-10-07.
- P7 n/a — no application code.
- P8 n/a — no telemetry wiring changes.
- P9 n/a — no orchestration changes.
- P10 applies — `.github/workflows/ci.yml` keeps the judge, its route and its pacing in `models.yaml` and `EVAL_RPM`; the provider routes through the same gateway.
- P11 n/a — no new untrusted input.
- P12 applies — `.github/workflows/ci.yml` passes the judge's credentials by secret name only, as before.
- P13 applies — `.agenticframework/providers.json` makes the one exception — `no_verdict` warns for the judged suites — a reviewed declaration; nothing that failed before passes now.
- P14 n/a — no fixture changes; the bars stay where they were calibrated.
- P15 applies — `.github/workflows/ci.yml` keeps pass, fail, no verdict and not gradable apart; a warned suite says it proves nothing on the commit.
- P16 applies — `.agenticframework/providers.json` declares the route for a judge out of quota: warn, and re-run the suite by `workflow_dispatch` the next day.

## Deviations

none

## Dependencies

- `agentsmith-runtime` moves from `@v2.1.0` to `@v2.2.1`; nothing else changes.

## Levers

- `declared-vs-enforced` — the provider CI asks is the one the declaration names, and the exception it lives with is declared.
- `failure-is-not-a-result` — a suite that was not judged is a warning that says so, never a quiet green.
- `environment-parity` — CI, the gates workflow and a deploy run the same release.
