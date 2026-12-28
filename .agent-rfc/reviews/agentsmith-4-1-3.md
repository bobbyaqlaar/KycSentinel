# Review — AgentSmith 4.1.3: the provider is `bobbyaqlaar/AgentSmithPvt`

Design: `.agent-rfc/designs/agentsmith-4-1-3.md`. Owner decision, 2026-12-28: every local tenant moves to v4.1.3 (burn-down
s71). The framework sync went first, as `agentsmith sync` printed it, commit `7de21b9`.

**Built evidence,** in a Python 3.11 environment built from this `requirements.txt`, so `agentsmith-runtime` 4.1.3 came from
`bobbyaqlaar/AgentSmithPvt@v4.1.3` (`cryptography` 50.0.2 with it), then the 4.1.3 tree installed editable, as CI's
"Install deps" does: `py_compile` sweep clean; `pytest test/` 142 passed (`AGENTSMITH_DIR` on a checkout with the tags, so the
pin test runs; 141 passed, 1 skipped without it, as on 4.0.0); `demo.py all` fires every control; telemetry conformance 10/10;
`process-gate security check` pass, 15 of 16 repository controls; `process-gate rules check` 11 absent, as on main. Each
workflow and `tenant.yaml` parse as YAML, `providers.json` as JSON.

## Pass 1 — findings: 2

1. **The pin test reported a name the tag has as missing** (`test-the-contract`, `when-the-fallback-fails`). At v4.1.3
   `load_model_registry` lives in `agentsmith/gateway_registry.py` and `agentsmith/llm_gateway.py` imports it back at module
   level; `agents/judge.py`'s `from agentsmith.llm_gateway import load_model_registry` resolves in the pinned environment.
   `test/test_pin_satisfies_the_code.py` collected only definitions and assignments, so it failed at v4.1.3. It skips
   locally without a tagged checkout, but CI's `AGENTSMITH_DIR` checkout holds the tag, so the change would have gone red
   there. **Fix:** names bound by a module-level `import` / `from … import` count as importable. **Checked both ways:** 3
   passed at v4.1.3; a probe file importing `agentsmith.llm_gateway.no_such_name_xyz` still fails it, naming that import.
   `agents/judge.py` keeps its import, because `test/test_analyst_judge.py` patches the name on `llm_gateway`.
2. **CD would have put the framework's private source into the staging image** (`secrets-and-credentials`). The rendered
   provider checkout lands at `.agentsmith-provider/` in the workspace, and `cd-staging.yml` builds with `docker build .`,
   whose `Dockerfile` does `COPY . .`. **Fix:** `.dockerignore` excludes `.agentsmith-provider/`. No token is in that
   folder (`persist-credentials: false`), but the source itself has no place in this image.

## Pass 2 — findings: 0

- **Every pin says v4.1.3 at AgentSmithPvt:** a sweep for `bobbyaqlaar/AgentSmith` (not `Pvt`), `v4.0.0` and `4.0.x`
  outside history finds only `README.md`'s licence link (intended) and the `ci.yml` comment that names the public repository
  as launch material. Ports stay `^4`; `tenant.yaml` says `4.1.x`, which the pin test checks against the tag.
- **Old tags:** what remains names past pins in the past tense (`resolve_hitl.py`, `test/test_hitl_path_is_reachable.py`,
  the pin test's docstring, `ci.yml`'s v1.2.0 note), except `worker.py`'s "NOT YET" comment, which still says this
  repository pins v1.3.0. That comment asks for a behaviour change (call `warn_if_declared_version_differs()`), so it is
  left for its own change, outside a pin move.
- **The two `uses:` steps are the framework's render,** `agentsmith.adopt.render_provider` at v4.1.3, not hand-written. A plain
  rename to `bobbyaqlaar/AgentSmithPvt/...@v4.1.3` would not resolve: this repository is private and AgentSmithPvt's Actions
  access is `none`. The gates workflow differs from the 4.1.3 template only there and in `runs-on`, where the template's
  `vars.AGENTSMITH_RUNNER` override falls back to the same `ubuntu-latest`.
- **Credentials:** both `insteadOf` rules scope the token to `https://github.com/bobbyaqlaar/AgentSmithPvt` for one step; the
  local install that produced the evidence above resolved the pin through exactly that rule. `AGENTSMITH_READ_TOKEN` is read
  by name only; it must now carry Contents: read on AgentSmithPvt — the owner's step.
- **4.1.x notes that do not reach this repository:** no `from runtime.` import; no committed knowledge graph (no `kg check`);
  no `agentsmith-sync.yml`; no `cryptography` pin; no `requirements.lock` install; `invariants` and `verified_tree` unset.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] n/a — pins, repository names, and the framework's own rendered steps
Group 2 · Quality / safety            [x] checked — pytest test/ 142 passed, demo.py all with every control firing, conformance 10/10, security pass, against the package the pin installs
Group 3 · Architecture / hygiene      [x] checked — one framework release, one provider repository, at every pin
Group 4 · Process                     [x] checked — design before the change; the framework sync as its own commit
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — the pin test no longer reports a present name missing, and still fails on a real one (mutation probe)
Group 7 · Auth & session integrity    [x] checked — the token read by name, scoped by insteadOf, not persisted by the provider checkout; no secret committed

Tests added/updated:      test/test_pin_satisfies_the_code.py counts module-level re-exports
Mutation-checked:          the pin test against a probe import the tag lacks — fails, naming it
Gates run:                 pytest test/, demo.py all, telemetry conformance, security check, rules check as above; the process gate on these commits
```
