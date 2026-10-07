# Review — evals-contract

Design: `.agent-rfc/designs/evals-contract.md`

## Pass 1 — findings: 3

- **This repository's hallucination dataset was refused by the contract it moved to.** Run through
  the launcher against AgentSmith 2.2.0, all 7 cases were "off the schema": their
  `retrieved_context` is `{id, text}` documents, which the judge has always rendered and 2.2.0's
  dataset schema did not allow. A provider defect, fixed in AgentSmith (`evals-dataset-shapes`,
  released as 2.2.1); every pin here moves to 2.2.1 rather than 2.2.0.
- **The sync moved the declaration's setup pin and not the workflow's.** `providers.json` said
  `@v2.2.0` after the sync while `agentsmith-gates.yml` — written under this repository's own
  design — still ran `@v2.1.0`, silently. Moved by hand to `@v2.2.1` in both; logged on AgentSmith's
  backlog.
- **The bars were read on a machine in local mode.** The first check resolved the judge to
  `falcon3:3b` — this repository's offline profile, chosen by the machine's mode — and the default
  bars. Re-read as CI sees it (no machine mode): `gemini-3-flash-preview`, credential
  `GEMINI_API_KEY`, bars 0.95 / 0.95 / 0.75 with the 0.05 hallucination ceiling — the ones
  `run-evals.py` applied, unchanged.

## Pass 2 — findings: 0

Each of the four eval steps run through `.githooks/process-gate` against the provider at this
commit's pin, with CI's environment and the judge's key empty (no quota spent): adversarial passes;
golden, fairness and hallucination answer no verdict and warn, as declared. The schedules, the
docs-only skip, the credential pass-through and `EVAL_RPM=12` are unchanged; the upload keeps every
suite's result file; `providers.json` validates under AgentSmith's evals v1 and gate v3 schemas.

In a clean Python 3.12 environment from `requirements.txt` with the framework at v2.2.1: 136 passed,
none skipped (`test_pin_satisfies_the_code.py` against the tag); the F-scenario drivers pass;
telemetry conformance 10/10; the strict security harness 24 pass, 1 declared gap (SEC-AUDIT-002);
the vendored `gcp-auth` matches v2.2.1's.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked — four steps call one launcher; the bars stay once, on the judge in models.yaml
Group 2 · Quality / safety            [x] checked — each step run through the launcher against the pinned provider; not_gradable and fail are now red
Group 3 · Architecture / hygiene      [x] checked — one framework release everywhere (checkout, setup steps, runtime pin, tenant.yaml)
Group 4 · Process                     [x] checked — design before code; DEVLOG entry; the sync in its own vouched commit; the provider defect fixed upstream first
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — a suite the judge did not grade is a warning that says so, by declaration; never a quiet green
Group 7 · Auth & session integrity    [x] n/a — credentials passed by secret name, as before

Tests added/updated:      none — CI configuration; the launcher's mapping is held by AgentSmith's evals contract tests
Mutation-checked:          n/a — no logic here; AgentSmith's evals_contract suite 10/10 covers the provider and launcher
Gates run:                 test/ (136 passed); demo.py all; telemetry conformance; strict security harness; the four eval steps through the launcher
```
