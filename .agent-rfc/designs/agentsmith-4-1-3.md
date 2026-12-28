---
status: active
scope:
  - requirements.txt
  - Dockerfile
  - .dockerignore
  - agents/_framework.py
  - test/test_pin_satisfies_the_code.py
  - .github/workflows/ci.yml
  - .github/workflows/cd-staging.yml
  - .github/workflows/agentsmith-gates.yml
  - .agenticframework/providers.json
  - .agenticframework/tenant.yaml
---
# AgentSmith 4.1.3: the provider is `bobbyaqlaar/AgentSmithPvt`

The owner decided on 2026-12-28 to move every local tenant to AgentSmith v4.1.3 (burn-down s71). This repository is on
4.0.0 (`6e0d58a`), so this is a MINOR within the same major: the 4.0.0 import rename is already done.

## Problem

4.1.3 moves the provider. The public `bobbyaqlaar/AgentSmith` becomes launch and marketing only, and holds no
`v4.1.3`. Every release from now on is in the private `bobbyaqlaar/AgentSmithPvt` (AgentSmith
`.agent-rfc/designs/private-provider.md`). This repository names the old repository in six places:

- `requirements.txt`'s `agentsmith-runtime` `@v4.0.0` (the URL `docker build` and Cloud Run resolve);
- `ci.yml`'s framework checkout (`repository: bobbyaqlaar/AgentSmith`, `ref: v4.0.0`), its access preflight, and the
  `insteadOf` URL that gives the pinned install its token;
- `Dockerfile`'s matching `insteadOf` URL;
- the setup step `@v4.0.0` in `agentsmith-gates.yml` and `providers.json`'s `gate.setup`;
- `gcp-auth@v4.0.0` in `cd-staging.yml`;
- `tenant.yaml`'s `framework.version: "4.0.x"`, and `agents/_framework.py`'s install hint, still `@v1.0.0`.

`agentsmith sync` went first, as its own commit (`7de21b9`): the launcher, `commit-msg` and `scaffold.json`. It leaves
`providers.json` and the three workflows alone, because this repository wrote them itself (4.1.3: "`tenant init`'s CI
and CD workflows are not refreshed by `sync`").

**A plain rename of the `uses:` lines does not work here.** KYC Sentinel is private, and AgentSmithPvt's Actions access
level is `none`, so `uses: bobbyaqlaar/AgentSmithPvt/.github/actions/<name>@v4.1.3` cannot resolve. 4.1.3 itself
renders the other route for every tenant: check AgentSmithPvt out with `AGENTSMITH_READ_TOKEN` into
`.agentsmith-provider/` and run the action from that local path.

What else 4.1.x changes that could reach this repository, checked:

- **No `from runtime.` import remains** (4.0.0 moved them).
- **No knowledge graph** is committed here, so the one-time `kg check` regeneration does not apply.
- **No `agentsmith-sync.yml`** here.
- **`cryptography>=50`** for `[hitl]`: this repository pins no `cryptography`, so pip takes what the runtime needs.
- **LangGraph** left `requirements.lock`: this repository installs `requirements.txt` and the checkout's package, not
  the lock.
- The gate's new `invariants` and `verified_tree` keys default to `off`; `process-gates.json` sets neither.

## Approach

- **Every pin says `v4.1.3`, every reference names `bobbyaqlaar/AgentSmithPvt`:** `requirements.txt`, the `ci.yml`
  checkout and preflight, both `insteadOf` URLs, `providers.json`'s `gate.setup`, `tenant.yaml` `4.1.x`, the
  `_framework.py` hint. Ports stay `^4`.
- **The two workflows that run an AgentSmith action use 4.1.3's own render.** `agentsmith-gates.yml`'s setup step and
  `cd-staging.yml`'s `gcp-auth` step go through `agentsmith.adopt.render_provider` at v4.1.3, the function adopt,
  init and sync write through. It inserts, after the job's own checkout, a checkout of AgentSmithPvt at `v4.1.3` into
  `.agentsmith-provider` (named for the secret it needs), a step that keeps that folder out of the tenant's tree, and
  runs the action as `uses: ./.agentsmith-provider/.github/actions/<name>`. The text is the framework's, not hand-made.
- **The provider stays out of the image.** CD's `docker build .` runs in the workspace, where the checkout now
  sits; `.dockerignore` excludes `.agentsmith-provider/` so the framework's private source never enters a layer.
- **The secret is the owner's.** `AGENTSMITH_READ_TOKEN` already exists for this repository (CI and staging use it for
  the pinned install). It must now have Contents: read on `bobbyaqlaar/AgentSmithPvt`. This change sets no secret.
- **The pin test counts re-exports.** 4.1.x moved `load_model_registry` into `agentsmith/gateway_registry.py`;
  `agentsmith/llm_gateway.py` imports it back at module level, so `agents/judge.py`'s
  `from agentsmith.llm_gateway import load_model_registry` still works at v4.1.3 (checked in an environment built
  from the pin). `test/test_pin_satisfies_the_code.py` collected only `def`, `class` and assignments, so it reported
  that name missing at v4.1.3, and would fail CI, whose checkout has the tag. A name bound by a module-level
  `import` or `from … import` is an importable attribute; the test collects those too. `agents/judge.py` keeps its
  import: `test/test_analyst_judge.py` patches `load_model_registry` on `llm_gateway`.
- **What stays:** sentences about past pins (`resolve_hitl.py`, the tests' docstrings, `worker.py`'s v1.3.0 note) and
  the README's licence link, which points at the public repository by the owner's choice.

## Pillars

- P1 applies — this record names each reference before the change, and why the `uses:` route differs from a rename.
- P2 n/a — no new structure; pins, repository names, and two workflow steps the framework renders.
- P3 n/a — no tracing change; 4.1.x adds span attributes upstream, additively, and this repository's spans are unchanged.
- P4 applies — `test/` runs against `agentsmith-runtime` installed from `requirements.txt` at v4.1.3, and `test/test_pin_satisfies_the_code.py` checks the code against that tag, now counting module-level re-exports as importable names.
- P7 n/a — no stack-specific rule changes.
- P8 n/a — the telemetry contract is unchanged; 4.1.x's attributes are additive and optional.
- P9 n/a — no orchestration change.
- P10 n/a — no routing change.
- P11 n/a — no change to how untrusted input is handled.
- P12 applies — `AGENTSMITH_READ_TOKEN` is read only by name, from secrets, as before; the provider checkout sets `persist-credentials: false`, and `insteadOf` still scopes the token to the one repository URL for one step.
- P13 applies — `.github/workflows/agentsmith-gates.yml` runs the gate from the AgentSmithPvt checkout at the pinned v4.1.3 setup step; without the secret the checkout fails and the gate is red, never skipped.
- P14 n/a — no fixture or baseline changes.
- P15 applies — the pin test no longer reads a re-exported name as missing, so its failure keeps meaning a real gap; the `ci.yml` preflight names the missing secret and AgentSmithPvt when the framework cannot be read, instead of a later clone error.
- P16 applies — every pin names `v4.1.3`; reverting this pull request restores 4.0.0 and the old repository together.

## Deviations

none

## Dependencies

none added — `agentsmith-runtime` is already a dependency; its source moves to AgentSmithPvt at v4.1.3.

## Levers

- `declared-vs-enforced` — `providers.json` says `^4` and `AgentSmithPvt@v4.1.3`, which is what CI checks out.
- `single-source-of-truth` — one release, one repository, at every pin; the workflow steps come from the framework's renderer.
- `test-the-contract` — the suite runs against the package the pin installs.
