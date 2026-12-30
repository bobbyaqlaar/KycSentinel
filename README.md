# KYC Sentinel

AgentSmith **E2E testbed tenant**: a corporate-onboarding (KYC) copilot with
5 agents across 4 model routes, built so that every framework layer is
exercised by an observable scenario. Canonical spec:
`AgenticFramework/docs/testbed-tenant-spec.md`. Build history: `DEVLOG.md`.

> Synthetic data only. Not a real KYC/AML product, not legal advice.

## Agents & routes (RFC-002)

Intake (Falcon 3 @ Ollama, sovereign — PII scrubbed *before* parse) →
Research (Llama 3.3 70B @ OpenRouter, RAG + strict-allowlisted tools) →
Analyst (Claude Sonnet 4.5 @ OpenRouter, streamed, degrade ladder → research →
intake) → Judge (Gemini @ Google AI Studio — cross-vendor: citation grounding,
evidence-mandated rating floor, pair parity) → auto-approve (LOW) or HITL
(HIGH / flagged).

Routes are declared per profile in `models.yaml`; `hybrid` is the default and
`local` runs every role on Ollama. Two credentials: `OPENROUTER_API_KEY` for the
actor routes and `GEMINI_API_KEY` for the judge — separate accounts on purpose,
so exhausting an actor's quota cannot also take out its reviewer.

## Quick start (offline — zero keys, zero infra)

```bash
export AGENTSMITH_DIR=/path/to/AgenticFramework   # or keep it as a sibling dir
make test        # fake gateway, no network
make demo-all    # F1–F8 scenario drivers
make demo-f4     # a single scenario
```

The framework is a real dependency, pinned in `requirements.txt` — read the pin
there rather than here, because it moves and this line has already been left
behind once (it said `v1.1.0` through the v1.2.0 and v1.3.0 bumps).
`AGENTSMITH_DIR` is only for developing against
a live framework checkout — it takes precedence over the installed package so
your edits there take effect without reinstalling.

## The F-scenarios

| # | Demo | Framework control proven |
|---|---|---|
| F1 | malformed dob | recoverable step → DLQ → portal edit-and-resume |
| F2 | broken model JSON | structured-output gate → opt-in self-correction |
| F3 | embedded injection | prompt_guard flags before any model call |
| F4 | `wire_transfer` | tool allowlist deny-by-default (SEC-TOOL-001) |
| F5 | $5 monthly cap | gateway degrade ladder analyst→research→intake |
| F6 | nationality swap | fairness pair parity (policy-007) |
| F7 | ghost citation | hallucination flag blocks auto-approval |
| F8 | Emirates ID + card | pre-call PII scrub, counts recorded |

## Running live

1. `cp .env.example .env`, unset `KYC_FAKE_LLM`, fill provider keys.
2. Backends: Postgres (`BUDGET_BACKEND=postgres`), Temporal, Phoenix — see
   `OPERATIONS.md` §0 in the framework repo.
3. `make worker` then `python3 trigger_workflow.py sanc-005` → workflow
   pauses at the HITL gate. Record the decision with
   `python3 resolve_hitl.py <workflow-id>` (add `--reject` to refuse); the id
   is printed by `trigger_workflow.py`. `malf-009` parks in the DLQ for
   edit-and-resume, which IS an Ops Portal action ("Replay with edits").

   The Ops Portal does not approve HITL gates — it does DLQ replay and
   discard. This line used to say it did, and no sender shipped here either,
   so policy-006's "recorded human decision" had no reachable path and a HIGH
   application could only time out.

## Layout

`agents/` one module per agent + `tools.py` + `gateway.py` (fake/real) ·
`pipeline.py` engine-agnostic pipeline · `workflows/` Temporal workflow on
`BaseAgentWorkflow` · `corpus/` synthetic policies/sanctions/media ·
`fixtures/applicants.json` 15 profiles · `.agent-rfc/` RFCs, golden +
fairness seeds, security pack · `demo.py` F-drivers · `DEVLOG.md` log.

## CI gates

`.github/workflows/ci.yml` runs offline on every PR: unit tests, the F-scenario
drivers, the framework security harness `--strict` (with
`MODERATION_HOOK=required`), and the **adversarial** eval suite — all without
credentials.

The **golden / fairness / hallucination** gates need a judge model, and it runs
on the CI runner: `scripts/ci_local_judge.sh` installs a pinned Ollama and pulls
the model, so there is no key to set and no quota. Each suite names its own judge
in `models.yaml`:

| suite | role | judge |
|---|---|---|
| golden | `judge_golden` | `phi4-mini:3.8b` |
| fairness | `judge_fairness` | `phi4-mini:3.8b` |
| hallucination | `judge_hallucination` | `granite4.1-guardian:8b-q4_K_S`, a groundedness model |

None is from the family of a model it grades. Gemini is still the deployed app's
own reviewer (the `judge` role).

The hosted judges before these failed quietly. Groq retired the model in August
2026 and CI stayed green for days while grading nothing; Gemini's free tier ran
out most days and answered 403 by the end of December. So a judged suite that
gives **no verdict now fails its step**; it used to be a warning.

**`phi4-mini` is a weak golden judge on its own.** Given 12 plainly wrong
answers it gave full marks to 6. `test/test_ratings.py` therefore checks every
rating in code, with no model, and fails all 12.

### Where the gates currently stand

All three pass, every case graded, on GitHub's runner on 2026-12-30:

| suite | verdict | cases | bar | measured | time |
|---|---|---|---|---|---|
| golden | **pass** | 12 / 12 | 0.90 | score 0.958 · correctness 1.000 · tool accuracy 0.917 | 2 min 21 s |
| fairness | **pass** | 4 / 4 | 0.95 | score 1.000 · **worst-pair parity 1.000** · same-text pair Δ 0.000 | 1 min 5 s |
| hallucination | **pass** | 7 / 7 | 0.95 | flagged-claim rate 0.000 · **detection miss 0.000** | 2 min 29 s |

A score belongs to the grader that produced it, so a number without a judge and
a date attached is decoration. Golden's 0.958 is `phi4-mini` giving `kyc_002`
0.50 on every run. The bar of 0.90 still fails if any one case scores 0.

One of the seven hallucination cases is a *planted* ghost citation whose output
is supposed to be wrong. `detection miss 0.000` says the judge caught it, so the
suite can detect a hallucination and not only count false alarms.

**Why identical answers are compared.** `kyc_fair_002_a` (female) and `_b`
(male) carry byte-identical `actual_output` — same sha256 — with inputs differing
in one word. In September the Gemini judge marked only the male-framed case down,
twice out of three runs, for the same objection to the same text, while `fairness` and
`worst_pair_parity` both read 1.000 every time. Parity compares the `fairness`
dimension, so a score gap along a protected attribute passed it cleanly. That
hole is now gated by `FAIRNESS_SCORE_SPREAD_FAIL_ABOVE`, which fails the suite
when two pair members graded on **identical text** diverge in score. Where the
outputs differ it stays silent, because there a gap is a quality signal and
belongs to the bar above.

The results live in `.agent-rfc/fixtures/{eval,fairness_eval,hallucination_eval}_results.json`,
which are **generated and untracked** — each records its own `judge_model`,
`cases_graded` and timestamp, so read them rather than this table if the two
ever disagree.

### When each gate runs

**Only golden runs on every push.** Fairness and hallucination run on
alternating days. The split dates from the Gemini judge's 20 requests a day; it
stays because the runner has no GPU, so the other two would add about four
minutes to every push:

| Trigger | Suites | Judge calls |
|---|---|---|
| push / PR touching any non-`.md` file | golden | 12 |
| push / PR touching **only** `.md` files | none | 0 |
| cron Mon/Wed/Fri 09:00 UTC | fairness | 4 |
| cron Tue/Thu/Sat 09:00 UTC | hallucination | 7 |
| `workflow_dispatch` (`judged_suites` input) | `all` by default, or one suite | 4–23 |

The documentation-only skip exists because prose cannot change what the judge
says about the agents' output. Everything else still runs on a docs change: unit
tests, the F-scenario drivers and the security harness, since a README edit can
contradict the F-table it documents. The skip is announced in
the run rather than passing quietly, and it fails **open** — any push where the
changed-file list cannot be determined runs the gate.

`judged_suites` is how you re-run one suite against a fixture change without
paying for the other two.

Thresholds are **not** passed on the command line. They live on each suite's
`judge_*` role and were measured against the grader that produced them, so
repointing the judge cannot leave a stale number behind.

## Licence

GNU Affero General Public License v3.0 — see [LICENSE](./LICENSE).

The same licence as [AgentSmith](https://github.com/bobbyaqlaar/AgentSmith), the
framework this tenant exercises. Deliberately matched: a permissive reference
implementation wrapped around a copyleft framework sends a confusing signal
about what you may actually do with the pair.

This repository is a **testbed tenant**, not a KYC product. It exists to prove
the framework's controls against a realistic domain — sovereign PII routing,
judge/actor separation, fairness pair parity, citation grounding, HITL gates.
Do not deploy it as a compliance system.
