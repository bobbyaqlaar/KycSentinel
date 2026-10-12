# Review — ops-contract

Design: `.agent-rfc/designs/ops-contract.md`

## Pass 1 — findings: 0

Over the branch, each claim checked in code or by running it:
- `worker.py` reports through the runtime's public `ops_contract` (`settings_from_tenant_yaml`, `configured`, `send`), the
  same three calls AgentSmith's `runtime/worker.py` makes. There is no second sender, and `send` holds the contract's
  rules: no redirect followed, fail-open, said once.
- The report runs after `load_env_file()`, so `.env`'s token is seen, and before `Worker(...)`.
  `test_reported_after_env_is_loaded_and_before_the_worker_runs` holds that order from the AST.
- The report reads `tenant.yaml` from the repository root, not the working directory, so a worker started elsewhere sends the
  same settings.
- `send` is synchronous inside `async def main`, but it runs once, before the worker starts, under the runtime's bounded
  timeouts (1 s connect, 2 s read).
- No file left names `OPS_PORTAL_SYNC_TOKEN` or `replay_webhook_secret`. The README describes the portal's replay and needs
  no change.
- The tests can fail. Removing the call, dropping the token check, and moving the report ahead of `load_env_file()` each
  failed exactly one of the four, and `worker.py` was restored byte for byte after each.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked — the runtime's ops_contract is the one sender; worker.py adds the call, not a client
Group 2 · Quality / safety            [x] checked — test/test_ops_settings.py (4): the declared settings, sent under a token, nothing without one, the start-up order; three mutations each caught
Group 3 · Architecture / hygiene      [x] checked — every pin at v2.4.0 (requirements.txt, ci.yml, agentsmith-gates.yml, providers.json), framework 2.4.x; no sync needed — no hook or rule template moved
Group 4 · Process                     [x] checked — design before code; DEVLOG entry
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — the worker prints the runtime's notes and says when the portal stored the settings; fail-open, said once
Group 7 · Auth & session integrity    [x] checked — the app's own Ops token replaces the shared one; the replay key's home is the portal and the worker's env, never a committed file

Tests added/updated:      test/test_ops_settings.py (4)
Mutation-checked:          3 hand mutations of worker.py, each caught; AgentSmith's ops_contract suite 7/7 holds the sender
Gates run:                 in a Python 3.11 env built as CI's (requirements.txt @v2.4.0 + the framework checkout at v2.4.0): pytest test/ 142 passed; py_compile; gcp-auth matches the framework's; demo.py all (8 controls fired); telemetry conformance 10/10; security check pass, 14 of 15 repository controls (as on main); rules check (11 absent, as on main); declared-contract 3; the worker's report against a stub portal sent budget_cap_usd 5.0 to /api/ops/ingest with a Bearer token. Judged evals not run: no agent output changes, and each run spends the judge's daily calls.
```
