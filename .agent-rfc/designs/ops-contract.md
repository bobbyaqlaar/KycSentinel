---
status: done
scope:
  - worker.py
  - .agenticframework/tenant.yaml
  - .agenticframework/providers.json
  - .github/workflows/ci.yml
  - .github/workflows/agentsmith-gates.yml
  - requirements.txt
  - .env.example
  - test/**
---
# This repository's Ops records, by the Ops contract (AgentSmith 2.4.0)

The owner asked on 2026-10-13 to move this repository onto AgentSmith's Ops contract
(`contract/ops/v1`, released in 2.4.0).

## Problem

Measured on `main`, 2026-10-13:

- **`tenant.yaml` tells an operator to commit the replay secret.** Its `hitl` comment says to put
  `replay_webhook_secret: <openssl rand -hex 32>` in a committed file. In 2.4.0 the portal issues the
  replay key (Administration › Apps). The worker holds it as `REPLAY_WEBHOOK_SECRET`, and a secret in
  `tenant.yaml` is never sent.
- **`.env.example` names the token every tenant shares.** It lists `OPS_PORTAL_SYNC_TOKEN`, which 2.4.0
  deprecates: its holder can add run records under any tenant. It lists no `OPS_PORTAL_TOKEN` and no
  `REPLAY_WEBHOOK_SECRET`.
- **This worker reports no settings.** `worker.py` is this repository's own, not AgentSmith's
  `runtime/worker.py`, so the runtime's start-up settings report never runs here. The portal never
  learns the $5 budget cap `tenant.yaml` declares. Run status and dead letters already go through the
  runtime (the gateway and the dead-letter queue), which reports them by the contract once the worker
  holds an Ops token.
- **Pins:** everything names v2.3.0 / `2.3.x`.

## Approach

- **The worker reports its settings at start-up**, as AgentSmith's own worker does. A
  `_report_settings()` in `worker.py` sends what `tenant.yaml` declares, through the runtime's
  `ops_contract.settings_from_tenant_yaml` and `send`, and prints the notes those return.
  - With no Ops token it sends nothing.
  - It fails open: a portal that is down or refuses never stops the worker. The runtime says so once.
  - It runs after `.env` is loaded and before the worker starts, so every later report goes under
    the same token.
- **`tenant.yaml`'s `hitl` comment** keeps the replay URL, which is sent as a setting. It says the
  replay key is issued by the portal and set as the worker's `REPLAY_WEBHOOK_SECRET`, never written
  here.
- **`.env.example`** names `OPS_PORTAL_TOKEN` (this app's Ops token) in place of
  `OPS_PORTAL_SYNC_TOKEN`, and adds `REPLAY_WEBHOOK_SECRET`, both commented, saying where each is
  issued.
- **A test** holds the two halves:
  - what `tenant.yaml` declares is what the portal gets: a budget cap of 5.0, and no note about a
    committed secret;
  - `_report_settings()` sends exactly that message, and sends nothing without a token.
- **Every pin moves to v2.4.0**, and `framework.version` to `2.4.x`.

**Not done, and why:**
- **No deploy step.** The worker reports for itself, and CD only runs a smoke job.
- **No `agentsmith sync`.** No hook or rule template changed between 2.3.0 and 2.4.0.
- **Secrets are the owner's.** The Ops token and the replay key are issued in the portal and set on
  the deployed worker.

## Pillars

- P1 applies — `.agent-rfc/designs/ops-contract.md` records the measured coupling before the change.
- P2 applies — `worker.py` reaches the portal only through the runtime's `ops_contract`; no second sender.
- P3 n/a — no traced code changes.
- P4 applies — `test/test_ops_settings.py` holds what the worker sends and that it sends nothing without a token.
- P7 n/a — no stack-specific rule changes.
- P8 applies — `worker.py` sends the declared settings over the contract's one ingest, under the app's own token.
- P9 n/a — no orchestration change.
- P10 n/a — no routing change; the budget cap the gateway enforces is unchanged, now also reported.
- P11 n/a — no untrusted input.
- P12 applies — `.agenticframework/tenant.yaml` stops asking for a committed replay secret; `.env.example` names the app's own token and the portal-issued key, never values.
- P13 n/a — no gate changes.
- P14 n/a — no fixture or baseline changes.
- P15 applies — `worker.py` prints the notes the runtime returns, e.g. a secret found in `tenant.yaml` is named and not sent.
- P16 applies — `worker.py` fails open: a portal that is down or refuses never stops the worker, and the runtime says so once.

## Deviations

none

## Dependencies

none — the runtime is already a dependency; its pin moves to v2.4.0.

## Levers

- `implemented-not-invoked` — the runtime's settings report never ran here, because this worker is the repository's own.
- `single-source-of-truth` — the budget cap and the replay URL are declared once, in `tenant.yaml`, and sent from there.
- `declared-vs-enforced` — the replay key's home is stated where an operator reads it, not a committed file.
