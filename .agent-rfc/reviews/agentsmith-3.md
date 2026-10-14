# Review — no copy of AgentSmith (AgentSmith 3.0.0)

Design: `.agent-rfc/designs/agentsmith-3.md`. Owner request, 2026-10-15: move KYC Sentinel onto 3.0.0.
The machine runs AgentSmith 3.0.0, so this repository's own gate judges these commits. The framework
sync went first, as `agentsmith sync` printed it: the launcher and `scaffold.json`, commit `2e14537`.

## Pass 1 — findings: 2

1. **The provider's rule render wrote eleven files this repository has never tracked**
   (`no-redundant-artifacts`). `rules render --write`, run to refresh the header after the version
   bump, created `.cursorrules`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `.agents/skills/*` and
   `.github/copilot-instructions.md`. None is tracked here, none is ignored, and none was present before.
   `rules check` allows "11 absent" on `main` and after this change. **Fix:** the eleven new files are
   removed, nothing is added, and `.cursorrules` leaves the design's scope.
2. **The design said the runtime's 3.0.0 changes miss what this repository imports**, and nothing had
   checked it (`declared-vs-enforced`). **Fix: checked, both halves.**
   - 3.0.0 changed `runtime/adopt.py`, `cli.py`, `sync.py` and `machine/*` (from `git diff v2.4.0
     v3.0.0`).
   - This repository imports `tracing`, `input_guardrail`, `temporal_client`, `structured_output`,
     `workflows.base_workflow`, `tenancy`, `prompt_guard`, `llm_gateway`, `config`, `vector_store`,
     `tool_registry`, `testing`, `moderation`, `judging` and `ops_contract`.
   - The sets are disjoint. The tests below run against the new pin anyway.

## Pass 2 — findings: 0

Over the branch:
- **Tests against the new runtime**, in an environment built as `ci.yml` builds it: Python 3.11,
  `pip install -r requirements.txt` (`agentsmith-runtime` resolved at `v3.0.0`), and AgentSmith
  `v3.0.0` installed editable from an export of the tag.
  - `pytest test/`: 141 passed, 1 skipped, the same 142 as at 2.4.0.
  - `demo.py all`: every control fired (recoverable step, self-correction, prompt guard, tool
    allowlist, degrade ladder, fairness parity, hallucination gate, PII scrub).
- **`gcp-auth`:** the removed copy is byte-identical to `v3.0.0`'s
  `.github/actions/gcp-auth/action.yml`, so staging authenticates exactly as before. The drift check
  that compared the two goes with the copy.
- **Pins:** no workflow, `providers.json` or `requirements.txt` still names 2.x or a local action.
  Every workflow and `providers.json` parse.
- **Unchanged:** `rules check` allows (11 absent), and no application file changes.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked — gcp-auth exists once, in the provider, at the pinned release
Group 2 · Quality / safety            [x] checked — pytest test/ 141 passed, 1 skipped, and demo.py all with every control firing, both at agentsmith-runtime v3.0.0 in CI's environment
Group 3 · Architecture / hygiene      [x] checked — one framework release everywhere (requirements.txt, ci.yml, agentsmith-gates.yml, providers.json ^3, tenant.yaml 3.0.x); no copy of AgentSmith left (verify_system --governed, 3.0.0)
Group 4 · Process                     [x] checked — design before the change; the framework sync as its own commit; no rule file added that this repository does not track
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — the drift check goes only with the copy it compared; nothing it guarded remains
Group 7 · Auth & session integrity    [x] checked — the same GCP secrets passed by name to a byte-identical action; no secret committed

Tests added/updated:      none — the existing suite runs against the new runtime pin
Mutation-checked:          n/a here — AgentSmith's own suites at v3.0.0
Gates run:                 pytest test/ and demo.py all in a Python 3.11 env built as CI's (runtime v3.0.0); rules check (allow, 11 absent); gcp-auth diffed against v3.0.0; every workflow and providers.json parse
```
