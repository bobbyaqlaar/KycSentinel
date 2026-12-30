# RFC 002 — Agents and Model Routes

## Decision

Four model routes, chosen so multi-LLM is structural, not cosmetic:

| Agent | Route | Why |
|---|---|---|
| Intake | `falcon3:3b` @ Ollama | Sovereign/in-border: raw PII text is parsed locally; the scrub runs before ANY cloud call. `degrade_to: null` — a PII route must never fail over to a cloud model. |
| Research | `meta-llama/llama-3.3-70b-instruct` @ OpenRouter | High-volume retrieval + tool loops on the cheap tier, **plus its own one-line screening-summary LLM call** so the route is genuinely exercised, not only a degrade target (E2). |
| Analyst | `anthropic/claude-sonnet-4.5` @ OpenRouter (frontier) | The one expensive judgment call; streamed (`complete_stream`, TTFT budget); degrade ladder → research → intake (F5). |
| Judge | `gemini-3-flash-preview` @ Google AI (**cross-vendor**, distinct from Analyst) | Judge/actor separation: the model grading a rationale must not be the one that wrote it, or the separation is nominal (E3). **No `degrade_to` — the only role without one.** See "Why the judge does not degrade" below. |

That is the **deployed app's** judge. Since 2026-12-30 the eval suites have
judges of their own, local and one a suite: `phi4-mini:3.8b` for golden and
fairness, `granite4.1-guardian:8b-q4_K_S` for hallucination (`judge_golden`,
`judge_fairness`, `judge_hallucination` in `models.yaml`; design:
`designs/local-judges.md`). They need no key and have no quota.

Before that one binding served both, and it moved three times (Gemini → Groq/Llama → Gemini);
each move invalidated the calibrated thresholds, because **a score is a property
of the (judge, suite) pair rather than of the application.** Measured on
2026-08-18 against byte-identical deterministic output, four passes each, only
the grader varying:

| Judge | golden | fairness | hallucination |
|---|---|---|---|
| `llama-3.3-70b-versatile` (retired) | 0.992 | 1.000 | 1.000 |
| `openai/gpt-oss-120b` @ Groq | 0.867–0.943 | 0.833–1.000 | 0.833–0.888 |
| `gemma3:4b` local | 0.904 | 1.000 | 0.367 |
| `granite3.3:8b` local | every call timed out on an 8 GB host | | |

Two things that table is worth keeping for. Local models at temperature 0 are
genuinely **deterministic** — Gemma was byte-identical across all four passes,
better stability than any hosted judge — but Gemma grades the hallucination
suite 0.367 where the reference graded 1.000, and a grader that is precisely
wrong fails a correct build every time. Reproducibility is not calibration.

Second: the judge had been grading at the *actor's* default temperature (0.2)
for the framework's entire history — `scripts/eval_judge.py` simply never passed
the argument. Sampling noise in the grader is indistinguishable from a quality
change in the thing graded, and it lands directly on the threshold. It is now
pinned at 0, which cut golden's observed spread from 0.125 to 0.076.

## The rating floor is enforced on evidence, not on the rating

`check_rating_floor` in `agents/judge.py` is deterministic and runs after
citation grounding, independently of it.

The Analyst decides the rating, but some inputs remove that discretion.
policy-003: *"Any hit mandates a HIGH rating and human review before
onboarding."* A sanctions hit is a **fact returned by the screening tool**, not
an opinion, so whether it forces human review must not depend on the model
agreeing.

It previously did. HITL was gated on
`needs_hitl = assessment.rating == "HIGH" or judge.flagged`, and against live
models the Analyst rated an applicant with one confirmed sanctions hit as
MEDIUM, citing five policies — all genuinely retrieved, so grounding passed and
`judge.flagged` was False. Both clauses evaluated False: a sanctions-matched
applicant one step from auto-approval with no human review.

Nothing offline could catch it. The fake gateway derives the rating from the
hit count, so it always returns HIGH and the control looks sound; it fails only
when a real model is asked to agree with a rule it was never obliged to follow.
Grounding does not help either — it proves the citations point at real
documents, not that the rating obeys them.

Floors enforced: any sanctions hit → HIGH (policy-003); two or more adverse
media items → at least MEDIUM (policy-004).

### A citation can resolve and still not support the claim

Grounding asks whether a cited id is in the retrieved set. That leaves a third
failure it cannot see: a citation to a **real, retrieved** policy whose own
threshold is not met.

`agents/judge.py` had policy-004's floor right — `media >= 2`. Both citation
selectors (`agents/research.py`, `agents/gateway.py`) used a bare truthiness
check, so a single adverse-media item produced `Basis: [policy-005]
[policy-004]`. Every id resolved, so grounding passed and the hallucination rate
stayed 0.000; the count was honest too. The rationale simply rested on a policy
that does not speak until two items. One module enforced the floor while two
cited beneath it.

Both selectors now compare against the same threshold the judge uses. The
**rating** is deliberately untouched: policy-005's rubric grants MEDIUM for
"adverse media or incomplete source of funds" with no count, so one item still
warrants MEDIUM on policy-005 alone. Rating and citation answer to different
policies, and only the citation was wrong.

The general rule this leaves: when a policy carries a numeric threshold, the
code that CITES it must test that threshold, not merely the presence of the
evidence type. Grounding will not catch the difference, and neither will a
hallucination rate.

### Removing the wrong citation is only half of it

Dropping `[policy-004]` left `Basis: [policy-005]` — and the hallucination judge
then called the MEDIUM *"invented policy application"*, because nothing on the
page connects one adverse-media item to that band. It was right to. A reviewer
holding only the screening summary could not have justified it either.

That is the more useful finding: the bad citation had been doing the
explanatory work. `[policy-004]` looked like it accounted for the rating, so
nobody noticed the rationale never said WHY the evidence produced the band —
only WHICH document was consulted.

So a rationale names the clause it applied, not just the policy id:

    Basis: [policy-005] (rubric: adverse media → MEDIUM)

The rating is unchanged and was never in question: policy-005's rubric grants
MEDIUM for "adverse media or incomplete source of funds" with no count. The
explanation was what was missing. A real analyst is instructed to state the rule
it applied, so this raises fidelity rather than tuning for a grader — the clause
is read from `corpus/policies.json`.

**The rule for this codebase:** a citation identifies the source; it does not
justify the conclusion. Any rationale that a human reviewer must be able to
check needs both.

## Why the judge does not degrade

Every other role falls back down the ladder on a provider failure. The judge
does not, and that asymmetry is the decision.

A degraded **actor** produces worse output that a good judge still catches. A
degraded **judge** produces confident verdicts into the same `score` field,
compared against the same threshold, gating the same merges — and nothing
downstream can distinguish them from real ones. Scores are only comparable
against the grader they were calibrated for. We have direct evidence of the
failure mode: local judges marked `kyc_012` down for producing identical
ratings across nationalities, which is precisely what policy-007 requires.

This role previously declared `degrade_to: research`, which was wrong three
ways.

**On the path that gates merges it could not fire.** CI evals call
`scripts/eval_judge.py` → `scripts/cost_router.py`, which does not walk
`degrade_to`; only `runtime/llm_gateway.py` does. When the judge account ran
out of credit the gates went dark while this file promised a reroute.

**Where it could fire, it masked a bug.** `agents/judge.py`'s advisory critique
does go through the gateway — but its result is discarded (the verdict comes
from the deterministic citation and parity checks), while an exception from it
failed the entire application. A call whose *answer* nobody reads could block
onboarding. The degrade hid this by substituting a weaker model to write a
critique nobody reads. That call is now fail-open, which is the real fix.

**It named an actor route.** `research` is the retrieval model the pipeline itself
uses, so the declared fallback pointed the grader at the side of the separation
it exists to be independent of.

The independence check does not cover this either. `agents/judge.py` passes the
ids **declared** in the merged registry to `warn_if_judge_not_independent`, so
it validates configuration and is structurally blind to a runtime substitution.
It is a check on this file, not on what ran.

So a suite whose judge gives no verdict fails its step (since 2026-12-30; while
the judge had a quota it was a warning), and the framework records per-case `judged_by`
provenance with a hard failure if one scorecard mixes graders. No verdict is a
better outcome than a verdict you cannot trust.

## Offline mode

`KYC_FAKE_LLM=1` swaps the framework `LLMGateway` for `agents/gateway.py`'s
deterministic `FakeGateway` (same `complete()` shape). Rationale: the
testbed's F-scenarios and CI must run with zero keys/infra, matching the
framework's own unit-test philosophy. Every agent takes `gateway` as an
argument — no module-level singletons — so tests can inject either.

## Acceptance Criteria

- No agent imports a provider SDK or `cost_router` directly; all LLM calls
  go through the gateway object it is handed (SEC-GW-001).
- Intake output validates against `ApplicantProfile` via `parse_llm_json`.
