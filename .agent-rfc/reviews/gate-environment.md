# Review — the process gate runs in the environment it needs

Design: `.agent-rfc/designs/gate-environment.md`. Reviewed against AgentSmith's
`docs/review-levers.md` (this repo's `levers_doc` is `@framework/`).

**Built evidence (2026-09-18):**

- **The failure, reproduced.** AgentSmith's current gate under a Python without pydantic (the
  runner's position) prints "process gate cannot run here" and exits 3. The `process-gates` job
  runs on push and pull request only; the last push here predates AgentSmith's G1, so every run
  since was scheduled, skipped the job, and stayed green.
- **The launcher.** `.githooks/process-gate` is byte-identical to AgentSmith's (`cmp`). With
  `AGENTSMITH_PYTHON` pointing at a Python 3.9 without pydantic, it tried that interpreter, got
  exit 3, moved on to `$AGENTSMITH_DIR/.venv` and ran the gate — the fallback the old launcher did
  not have. With `AGENTSMITH_DIR` at the framework checkout, `ci` over the last three commits
  passes.
- **The job.** `ci.yml` parses; the new steps sit between the framework checkout and the gate,
  install from the checkout's own `scripts/requirements-gate.txt`, and set up Python 3.11 — the
  `test` job's version.

## Pass 1 — findings: 0

Every lever over the diff. Considered and declined:

- Installing the gate's packages without `actions/setup-python`, as AgentSmith's Self-Test does.
  The runner's system Python is whatever `ubuntu-latest` ships — it moves to Ubuntu 26 from
  October 2026 — and this repo's `test` job already pins 3.11. The same version in both jobs is
  the smaller surprise.
- Refreshing `.claude/settings.json` to AgentSmith's current hooks (the shell pre-check and the
  `--ide` adapters). That is a new adoption with its own behaviour, not this fix.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session

Tests added/updated:      none — CI configuration and a copied launcher; the push's own
                          process-gates job is the test of the job
Mutation-checked:          n/a — no code path of this repo's own
Fixtures re-pinned:        none
Gates run locally:         the gate under an interpreter without pydantic (cannot run) and
                          through the new launcher (passes); YAML parse of ci.yml
Declared gaps:             the job is proven only by the next push, which this change is
```
