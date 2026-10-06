# Review — governance-v2-1-0

Design: `.agent-rfc/designs/governance-v2-1-0.md`

## Pass 1 — findings: 1

- **The design's dependency list was written from memory**, naming packages (`requests`,
  `importlib-metadata`, `deprecated`) that OpenTelemetry 1.45.0 does not pull in and missing two
  it does (`opentelemetry-exporter-otlp-common`, `opentelemetry-exporter-http-transport`).
  Replaced by the resolved tree from a clean environment.

Checked and found right: the gates workflow is AgentSmith v2.1.0's template byte for byte with the
setup reference filled; its job keeps the name "Process gates (design + review)"; `ci.yml`'s
remaining framework checkout is the only one and is pinned to `v2.1.0`; the vendored `gcp-auth`
matches v2.1.0's, so the drift step stays green; CI installs `requirements.txt`, so OpenTelemetry
reaches the tests and `pip install -e` of the pinned checkout provides `agentsmith` for the
conformance step; `.githooks/chain` and `.githooks/pre-commit` are byte-identical to v2.1.0's.

## Pass 2 — findings: 0

In a clean Python 3.12 environment from `requirements.txt` with the v2.1.0 pin: 136 passed, none
skipped (the tracing test runs for the first time). Removing the run binding from `pipeline.py`
fails `test_every_pipeline_span_belongs_to_a_run`; removing it from the activities fails
`test_an_activity_binds_its_role_the_tenant_and_the_workflows_run`. AgentSmith's telemetry
conformance against `scripts/telemetry_smoke.py`: 10/10, 50 spans, 50 inside a run — before the
bindings it was 10/10 with 0 inside a run, the identity check judging nothing.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked — the gates workflow is the framework's template; one `_step` binder for the activities
Group 2 · Quality / safety            [x] checked — two identity tests, each shown to fail without its binding
Group 3 · Architecture / hygiene      [x] checked — one framework checkout left, pinned; OpenTelemetry a direct dependency
Group 4 · Process                     [x] checked — design before code; DEVLOG entry; sync in its own vouched commit
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — the always-skipped tracing test runs; conformance fails on nothing exported
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session

Tests added/updated:      test/test_tracing.py (+2: a pipeline run's spans carry run.id; an activity binds role, tenant, run)
Mutation-checked:          yes — each binding removed by hand, its test fails
Fixtures re-pinned:        none
Gates run locally:         pytest test/ in a clean 3.12 env on the v2.1.0 pin (136 passed);
                          agentsmith conformance --port telemetry --emitter (10/10, 50 in a run);
                          the gcp-auth drift diff against v2.1.0
Declared gaps:             the security harness and evals still run framework scripts by path
                          (pinned) until AgentSmith's C6/C7 contracts; no pillar registry declared
```
