# Review — the eval suites are judged locally

Design: `.agent-rfc/designs/local-judges.md`.

## Pass 1 — findings: 3

1. **Both judge caches shared one folder.** On a manual run of all suites each would have saved both models, about 15 GB
   against GitHub's 10 GB a repository. Each model has its own folder now, and the first server is stopped before the
   second starts. (`resource-bounds`)
2. **`providers.json` still declared `no_verdict: warn` for all three suites**, for a quota that no longer exists. A local
   judge that failed would have left a green step. Removed. (`declared-vs-enforced`)
3. **The suite conditions were copied onto three steps each.** One step, `judged`, works them out now. (`single-source-of-truth`)

## Pass 2 — findings: 0

- **When suites run is unchanged:** the three conditions in `judged` were compared with the ones they replace, term by term.
- **The digest check can fail:** with a stub server the script accepts the right digest, cold and warm (a warm run pulls
  nothing), refuses a wrong one, and refuses a port something else already holds.
- **The app is untouched:** `agents/judge.py` still resolves the `judge` role to Gemini in the `hybrid` profile.
- **Not known at this pass:** how long the judges take on GitHub's runner, which has no GPU. Pass 3 measured it.

## Pass 3 — findings: 0

All three suites were run on GitHub's runner by `workflow_dispatch`, at `ca775c4` (run 52755388188), from empty caches:

| Suite | Judge | Result | Judging | Install and pull |
|---|---|---|---|---|
| golden | `phi4-mini:3.8b` | 0.958 against 0.90, 12 of 12 graded | 2 min 21 s | 25 s |
| fairness | `phi4-mini:3.8b` | 1.000 against 0.95, 4 of 4 graded | 1 min 5 s | shared with golden |
| hallucination | `granite4.1-guardian:8b-q4_K_S` | no clean case flagged, the planted ghost citation caught, 7 of 7 graded | 2 min 29 s | 36 s |

The scores equal the ones measured on a Mac. Granite Guardian needs about 21 s a call here, so the faster HalluGuard is not
needed. The two caches are separate (2.3 and 4.5 GiB). `README.md` and RFC-002 now describe these judges.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one install script and one place for the suite conditions.
Group 2 · Quality / safety — [x] checked — `shellcheck` clean; the script stops on the first error.
Group 3 · Architecture / hygiene — [x] checked — per-suite roles, as AgentSmith 4.1.4 defines them; the app's role is separate.
Group 4 · Process — [x] checked — design before the commit; the last pass has 0 findings; nothing merged without the owner.
Group 5 · Intuitive UI — [x] n/a — no screen changes.
Group 6 · Signal integrity — [x] checked — no verdict is red; what `phi4-mini` misses is written next to its bar.
Group 7 · Auth & session integrity — [x] n/a — no auth code changes.
Group 8 · Security engineering — [x] checked — Ollama pinned by SHA-256, models by digest; the judged steps receive no key.
Group 9 · Regulation & compliance — [x] n/a — no compliance file changes.
Group 10 · Code optimisation — [x] n/a — no runtime code changes.
Group 11 · Invariants, not instances — [x] checked — I1 runs before every judged suite; I2 read for both profiles.

Tests added/updated:      none — the judges are exercised by the suites themselves on GitHub's runner.
Mutation-checked:          yes — a wrong digest makes `scripts/ci_local_judge.sh` exit 1.
Fixtures re-pinned:        none — the datasets are unchanged.
Gates run:                 `pytest test/` 226 passed; `shellcheck`; the process gate on this commit.

Levers reviewed: `identity-not-label`, `declared-vs-enforced`, `honest-assurance`, `single-source-of-truth`, `guards-must-be-able-to-fail`.
