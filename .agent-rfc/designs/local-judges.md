---
status: active
scope:
  - models.yaml
  - .github/workflows/ci.yml
  - .agenticframework/providers.json
  - scripts/ci_local_judge.sh
---
# The eval suites are judged locally

## Problem

CI's judged suites use the `judge` role: Gemini, over the network, 20 requests a day on its free tier. Since late
December it answers 403, so the golden suite gives no verdict and `main` is red. Fairness and hallucination were already
split across weekdays to fit the quota, and `providers.json` declares `no_verdict: warn` for all three suites because of it.

The same role is the deployed app's reviewer (`agents/judge.py`), which runs where there is no Ollama. So the role cannot
simply be pointed at a local model.

## Approach

AgentSmith 4.1.4 lets each suite name its own judge.

- **`models.yaml`:** `judge_golden` and `judge_fairness` use `phi4-mini:3.8b`; `judge_hallucination` uses
  `granite4.1-guardian:8b-q4_K_S`, a groundedness model (owner's choice, 2026-12-30). The `local` profile binds the same
  three. The `judge` role keeps Gemini for the app and loses its pass marks, which nothing reads any more.
- **Pass marks:** golden 0.90 (owner, 2026-12-30), fairness 0.95, hallucination 0.95.
- **`scripts/ci_local_judge.sh`:** installs a checksum-pinned Ollama and pulls the model, and refuses a model whose digest
  is not the measured one. `ci.yml` caches each model's folder separately.
- **`providers.json`:** the three `no_verdict: warn` exceptions go. There is no quota and no key now, so no verdict means
  the gate is broken, and that should be red.
- **When suites run** does not change. The conditions move into one step, `judged`, so they are written once.

`phi4-mini` alone is a weak golden judge: it gave full marks to 6 of 12 plainly wrong answers. `test/test_ratings.py`
(design: `.agent-rfc/designs/rating-check.md`) covers the rating itself in code.

## Invariants

- I1 — each judged suite is graded by a model whose digest is the one its pass mark was measured on
  - oracle: Ollama's own `/api/tags` digest, compared in `scripts/ci_local_judge.sh`
  - cases: the right digest, a wrong digest
  - enforcement: the `Local judge` steps in `ci.yml`, before each suite
- I2 — no actor model grades itself
  - oracle: the actor and judge ids in `models.yaml`, both profiles
  - cases: `judge_golden`, `judge_fairness`, `judge_hallucination` in `hybrid` and `local`
  - enforcement: review; AgentSmith warns when a judge is the analyst's model

## Pillars

- P1 applies — owner's requests of 2026-12-30; this record, `.agent-rfc/designs/local-judges.md`, before the commit.
- P2 applies — AgentSmith's per-suite roles and Ollama's own API; one 60-line script, no package added.
- P3 applies — the evals in `ci.yml` change grader; the suites and their cases do not.
- P4 applies — `pytest test/`, and all three suites run on GitHub's runner by `workflow_dispatch` before the merge.
- P7 applies — `shellcheck` on `scripts/ci_local_judge.sh`.
- P8 n/a — no telemetry emitted or changed.
- P9 n/a — no orchestration change.
- P10 applies — `models.yaml` routes three eval roles to local models at no cost per call; actor routes are untouched.
- P11 n/a — the judges read this repository's own fixtures.
- P12 applies — `ci.yml`'s judged steps no longer receive any provider key.
- P13 applies — `providers.json` loses three exceptions, so the gate is stricter. The golden bar goes 0.95 to 0.90 by the owner's decision, because a bar belongs to its grader.
- P14 applies — the datasets in `.agent-rfc/fixtures/` are unchanged; the measured scores are in `README.md`.
- P15 applies — no verdict is red now, not a green step with a warning (`providers.json`).
- P16 applies — no fallback judge in `models.yaml`: a judge that cannot answer fails the suite.

## Deviations

none

## Dependencies

- Ollama 0.40.22 (MIT), on the CI runner only, pinned by SHA-256.
- `phi4-mini:3.8b` (MIT) and `granite4.1-guardian:8b-q4_K_S` (Apache-2.0), pinned by digest.

## Levers

- `identity-not-label` — a tag can be re-pushed; the digest is what was measured.
- `declared-vs-enforced` — the exception outlived its reason, so it is removed.
- `honest-assurance` — what `phi4-mini` misses is written next to its pass mark.
