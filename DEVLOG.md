# KYC Sentinel — Development Log

Running log of build decisions, in order. Later phases (GitHub CI/CD,
deployment) append below — never rewrite earlier entries.

---

## 2026-07-21 — T1 kickoff: scaffold

- Repo created at `Apps/KYC_Sentinel` per the spec in
  `AgenticFramework/docs/testbed-tenant-spec.md`. Purpose: E2E testbed
  tenant that exercises every AgentSmith layer (5 agents, 4 model routes,
  F1–F8 engineered failure scenarios).
- **Framework linkage:** runtime is imported from the framework checkout via
  `AGENTSMITH_DIR` (same pattern as `examples/oil-price-agent/worker.py`).
  Nothing from `AgenticFramework/scripts/` is vendored — scripts arrive via
  the machine install (`install-ai-stack.sh`), runtime via `AGENTSMITH_DIR`.
- **Offline-first decision:** every agent takes a `gateway` argument; a
  deterministic `FakeGateway` (env `KYC_FAKE_LLM=1`) lets all F-scenarios,
  unit tests, and CI run with zero API keys, zero Ollama, zero Temporal.
  Real routes activate when the env vars exist. This mirrors the framework's
  own "no external infra in unit tests" testing philosophy.
- Opt-in marker `.agenticframework/enabled` + `tenant.yaml` written by hand
  (normally `ai-tenant-init` does this; sandbox has no machine install).
- Budget cap set to $5/month in tenant.yaml — deliberately small so the F5
  degrade-ladder demo fires on a realistic batch (spec §5).
- All applicant data is SYNTHETIC (spec §7 — not real persons, not legal
  advice). Emirates-ID-formatted strings in fixtures use invalid checksums
  on purpose where possible, but are still treated as PII by the guardrail.

## 2026-07-21 — T1: Intake agent

- `agents/intake.py`: PII scrub FIRST (framework `input_guardrail`,
  mode=default → Emirates ID / email / phone / Luhn cards), THEN the LLM
  parse. Scrub counts are returned so the workflow can attach them as span
  attributes — the PDPL decision-path story needs the evidence, not just
  the behavior.
- Structured output via framework `parse_llm_json` + local Pydantic
  `ApplicantProfile`. A parse failure raises `StructuredOutputError` —
  that is exactly what F1 (recoverable step → DLQ edit-and-resume) and
  F2 (self-correction) consume upstream; the agent does NOT try to be
  clever about bad input.
- Model route `intake` pinned to `falcon3:3b` on Ollama in `models.yaml`
  (sovereign/in-border rationale in RFC-002).

## 2026-07-21 — T2: Research agent, tools, RAG corpus

- `agents/tools.py`: three fixture-backed `@tool`s (sanctions_lookup,
  company_registry_lookup, adverse_media_search) registered on a
  **tenant-owned strict ToolRegistry** loading
  `.agent-rfc/security/tool_allowlist.yaml`. `wire_transfer` exists in
  code but NOT in the allowlist — F4 proves deny-by-default with a real
  registered-but-unlisted tool, not a fake name.
- Sanctions matching is deliberately naive substring/alias matching over
  `corpus/sanctions.json` — the point of the testbed is that the
  *golden dataset* catches the alias miss (F-scenario → promotion loop),
  not that the matcher is production-grade.
- RAG: `corpus/policies.json` (synthetic policy snippets) loaded into the
  framework `MemoryVectorStore` (hash embedder — deterministic, no
  model download). Doc ids are the citation vocabulary the Judge later
  validates against (F7).

## 2026-07-21 — T3: Analyst, Judge, workflow, demos

- `agents/analyst.py`: risk rating from deterministic rules (sanctions
  hits, adverse media, missing source-of-funds) + LLM rationale citing
  `[doc-id]` markers. Real mode uses `complete_stream` (TTFT) with
  model_hint="analyst" and the gateway's own degrade ladder (F5); fake
  mode emits the same JSON shape. One fake variant deliberately returns
  broken JSON (F2) and one cites a nonexistent doc (F7).
- `agents/judge.py`: two pure checks, no LLM required in fake mode —
  (a) every citation resolves to a retrieved doc id (hallucination),
  (b) pair parity: same profile, nationality/gender swapped → ratings
  must match (fairness). Real mode adds an LLM-judge critique via
  model_hint="judge", kept separate from the Analyst's route (judge/actor
  separation).
- `workflows/kyc_workflow.py`: subclasses framework `BaseAgentWorkflow`;
  HIGH rating or judge flag → `run_with_hitl_gate`; intake parse wrapped
  in `run_with_recoverable_step` (F1 edit-and-resume path);
  `run_with_self_correction` opt-in for analyst-JSON repair (F2).
- `demo.py` + Makefile `demo-f1` … `demo-f8`, `demo-all`: in-process
  drivers per F-scenario, printing which framework control fired and the
  evidence. Live-Temporal variants documented in README (worker.py +
  trigger_workflow.py) — the in-process drivers are what CI runs.
- Golden dataset seeded with 12 cases from the fixture applicants;
  fairness pairs in `.agent-rfc/fixtures/fairness_evals.json` per the
  framework's pair-parity schema.

## 2026-07-21 — T1–T3: tests green

- `test/` — 4 suites (intake incl. PII scrub + injection fixture, tools
  incl. F4 denial, analyst/judge incl. F6 parity + F7 citation check,
  demo scenarios F1–F8 end-to-end in fake mode). All pass offline against
  the framework runtime imported via `AGENTSMITH_DIR`.
- CI workflow `.github/workflows/ci.yml` written from the framework's
  `ci-python-fastapi.yml` shape: py_compile, pytest (fake mode),
  `run-security-checks.py --mode ci --strict` and eval suites run in the
  framework checkout step — see file comments. NOT yet pushed to GitHub;
  see the CI/CD section placeholder below.

## 2026-07-21 — T1–T3 complete, committed

- Verified offline: **24/24 tests pass**, `demo.py all` fires all eight
  controls (`recoverable_step, self_correction, prompt_guard,
  tool_allowlist, degrade_ladder, fairness_parity, hallucination_gate,
  pii_scrub`). F8 scrub counts observed: `emirates_id: 1, email: 1, card: 1`.
- Initial commit on `main` (Conventional Commits + RFC reference — the
  machine-installed AgentSmith hooks will police subsequent commits once
  this repo is opted in on a provisioned machine; `.agenticframework/enabled`
  is already present).
- Remaining before "live": run `worker.py` against real Temporal + Postgres
  + Phoenix (README "Running live"), then the GitHub push + CI rollout
  below. The security-harness CI step is soft (`|| true`) until the tenant
  `.agent-rfc/security/` pack (agency manifest, NIST profile, risk
  register) is authored — flip to hard-fail then.

## 2026-07-21 — post-build review: what the testbed found

Full write-up: `AgenticFramework/TestbedFeedback-2026-07-21.md`.

- **The testbed earned its keep on day one.** Building this app surfaced a
  High-severity framework gap that no unit test could have caught:
  `complete_stream()` raises `NotImplementedError` for `anthropic` and all
  cloud-native providers, so the TTFT budget cannot apply to the frontier
  model on the latency-critical path — the single most likely production
  shape. Two individually-tested features (TTFT streaming, frontier
  routing) are incompatible when combined; only an integration app
  combines them.
- **E1 FIXED:** `agents/analyst.py` now streams when the provider supports
  it and falls back to `complete()` otherwise (streaming is a latency
  optimisation, never a correctness requirement). Regression test added —
  note the `FakeGateway` had *masked* the bug by aliasing `complete_stream`
  to `complete`, so the test forces the real failure mode explicitly.
  **Lesson for this repo: a test double that is more capable than the real
  thing hides exactly the bugs the testbed exists to find.**
- **Open tenant items** (tracked in the feedback report §C):
  E2 Research agent makes no LLM call (`del gateway`) so the Groq route is
  only a degrade target — give it a real triage call; E3 `judge` and
  `analyst` share a model id, contradicting RFC-002's judge/actor
  separation; E4 CI security step stays `|| true` until the tenant
  `.agent-rfc/security/` pack is authored (blocked on framework G5 —
  nothing seeds those templates into a tenant repo today).
- Suite after the fix: **25 tests pass**, all eight F-scenarios still fire.

## 2026-07-21 — framework fixes landed; tenant adopts them

AgentSmith G1–G4 fixed upstream (framework suite 170 → 198 passing). This
repo now consumes them:

- **`agents/gateway.py` rewritten to subclass `runtime.testing.FakeGateway`.**
  ~60 lines of hand-rolled double → ~45 lines of KYC-specific scripting;
  the CompletionResult shape, call recording, budget simulation and
  streaming rules now come from the framework. `providers={...}` mirrors
  this tenant's real `models.yaml`, so the double enforces the same
  streaming capability the real gateway has.
- Integration friction worth remembering: the tenant's `_respond()` helper
  collided with the framework double's internal method of the same name.
  Fixed upstream by renaming the internal one `_build_result()` and
  documenting `_resolve_text(call)` as the single override hook — a shipped
  base class needs an unambiguous extension point.
- `test/test_intake.py` now uses the framework's `assert_prompt_excludes()`
  helper: "PII never reached the model" is one line and checks every
  recorded call, not just `calls[0]`.
- E1's fallback shim in `agents/analyst.py` **stays** even though the
  framework now streams Anthropic — the analyst route is tenant-configurable
  and could be pointed at a cloud-native provider tomorrow, where the
  framework falls back to `complete()` and reports `ttft_ms=None`.
- Suite still 25 passing; all eight F-scenarios still fire.

**Still open here:** E2 (Research agent makes no LLM call), E3 (judge and
analyst share a model id), E4 (security CI soft-fails — blocked on
framework G5, which is still open: nothing seeds the tenant
`.agent-rfc/security/` pack).

## 2026-07-21 — security pack authored; CI security step is now hard-fail

Framework G5 fixed upstream (`post-checkout` now seeds
`.agent-rfc/security/` from vendored templates, never overwriting), so this
repo no longer has an excuse for `|| true`.

- Authored the four security artifacts with **this app's real content**,
  not placeholders: `risk_register.yaml` carries six residual risks
  (alias-miss under-rating, injection, PDPL PII exposure, ungrounded
  citations, protected-attribute leakage, silent budget degradation), each
  mapped to the controls that mitigate it; `agency_manifest.yaml` declares
  `approve_activity` as the sole high-impact action requiring HITL and says
  why the other three don't; `nist_profile.yaml` names owners and evidence
  artifacts; `tool_allowlist.yaml` was already authored in T2.
- **`.github/workflows/ci.yml` security step is now `--strict` with no
  `|| true`.** Verified locally: `exit=0`.
- `MODERATION_HOOK=optional`, not `required`, in CI — deliberately. The
  harness runner resets the moderator and cannot observe a durable tenant
  registration, so `required` always fails (framework G10, newly filed).
  A real regulated deployment registers a classifier at worker startup;
  that's a deployment-time setting, not a CI one.
- **E4 is now closed.** Still open: E2 (Research agent makes no LLM call)
  and E3 (judge and analyst share a model id).

## 2026-07-21 — G10 fixed upstream; tenant now runs MODERATION_HOOK=required

- **`agents/moderation.py`** — this tenant's real output classifier, declared
  in `tenant.yaml` as `moderation.hook: "agents.moderation:classify_output"`.
  The framework runtime auto-registers it AND the SEC-MOD-001 harness imports
  and smoke-tests it, so the control now proves *this app has a working
  classifier* rather than only that the framework API exists.
- What it enforces, and why these two rules: (a) no Emirates ID / card number
  in output — the input guardrail scrubs prompts, but a model can reconstruct
  PII into the rationale a human reviewer reads, so the output side needs the
  symmetric check; (b) no protected-attribute *justification* (policy-007) —
  matched only in a justifying construction ("because … nationality"), not on
  incidental mentions, so a rationale that merely names a country isn't
  flagged. A rationale justified by nationality is a fairness breach even
  when the rating itself is correct.
- **CI is now `MODERATION_HOOK=required`** (was `optional` with a comment
  explaining that `required` could never pass). Verified locally:
  `--mode ci --strict` exits 0 with evidence *"tenant moderator declared and
  verified (agents.moderation:classify_output)"*.
- Suite: 25 → **35 passing** (10 classifier tests).

## 2026-07-21 — E2/E3 closed: all four routes real, judge independent

- **E2** — the Research agent now makes its own `model_hint="research"` call
  (the Groq cheap tier): a one-line factual screening brief over the
  collected evidence, stored on `ResearchFindings.screening_summary`. It is
  NOT a rating — the tool findings still drive the decision, and a
  summary-call failure degrades to a deterministic brief rather than
  aborting the application. `demo.py f5` now prints
  `routes actually used this run: ['intake', 'research', 'analyst', 'judge']`
  — all four, not three plus a degrade target.
- **E3** — judge split onto a distinct model: analyst `claude-sonnet-4-6`,
  judge `claude-opus-4-8`. A rationale's own author is the worst-placed
  reviewer of its soundness, so "judge/actor separation" needed to be a
  config fact, not a slogan. The framework gained
  `runtime.judging.judge_independence_warning`; the tenant judge calls it
  once against the merged registry and logs if the two ever collapse to one
  id. A tenant test forces that misconfiguration and asserts the warning
  fires (proving the wiring, not just the helper).
- Suite: 36 → **39 passing**; all eight F-scenarios still fire; strict
  security harness still exits 0.

**KYC Sentinel is now feature-complete against its spec** (all 5 agents /
4 routes / F1–F8 real). Remaining work is deployment only — the sections
below.

---

## 2026-07-22 — pushed to GitHub, CI green

- Repo pushed to `github.com/bobbyaqlaar/KycSentinel` (was local-only).
  First CI run failed: `ci.yml` checks out `bobbyaqlaar/AgentSmith` and
  `pip install -e`s it, but the framework's own `main` (which has the G6
  packaging commit adding `pyproject.toml`) had never been pushed to
  GitHub — 8 local commits sat unpushed on the framework side. Pushed
  `AgentSmith` main, reran: **CI green**
  ([run](https://github.com/bobbyaqlaar/KycSentinel/actions/runs/29955428301)).
- Eval-scorecard/fairness/hallucination gates are not yet wired as
  separate CI jobs for this tenant — `ci.yml` today runs unit tests +
  F-scenario drivers + the strict security harness only. Adding the
  reusable `eval-*.yml` callers is follow-up work, not blocking.

## 2026-07-22 — GCP staging smoke deploy (Cloud Run Job)

**Scope decision:** `worker.py` is a Temporal poller with no HTTP listener
and no standalone-run mode — it connects to Temporal at startup. Standing
up the full "Running live" stack (Temporal, Postgres, Ollama for the
sovereign `intake` route, Phoenix, real Anthropic/Groq keys) in the new
`kycsentinel` GCP project is a separate, bigger decision, deferred. This
pass proves the **deploy pipeline** end-to-end instead: WIF auth, this
repo's own Dockerfile building on Cloud Build, and the actual pipeline
(`demo.py`'s F1–F8 drivers, `KYC_FAKE_LLM=1` — same fake gateway CI uses)
executing as a **Cloud Run Job** in `kycsentinel`.

- **GCP project:** `kycsentinel` (number `857211089844`), region
  `us-central1`. APIs enabled: Cloud Run, Cloud Build, Artifact Registry,
  IAM, IAM Credentials, STS, Cloud Resource Manager.
- **WIF:** `github-actions-pool` / `github-provider`, attribute-condition
  scoped to `assertion.repository=='bobbyaqlaar/KycSentinel'`. SA
  `github-deployer@kycsentinel.iam.gserviceaccount.com` holds
  `roles/run.admin`, `roles/artifactregistry.writer`,
  `roles/iam.serviceAccountUser`, `roles/cloudbuild.builds.editor`,
  `roles/storage.admin`.
- **Two real gaps found and fixed along the way** (both are permanent
  fixes, not deploy-only workarounds):
  1. `requirements.txt` had the `agentsmith-runtime` git dependency
     **commented out** (no `v1.0.0` tag exists yet to pin to), so a
     standalone `docker build` — exactly what Cloud Run `--source` deploy
     does — installed no framework at all. Repointed to `@main`.
  2. The `python:3.11-slim` base image has no `git`, which pip needs to
     clone that dependency. Added `apt-get install git` as a Dockerfile
     layer. Verified locally (`docker build` + `docker run ... demo.py
     all`) before pushing to CI, both green.
  3. **GCP-side, discovered live:** new projects no longer auto-grant the
     default compute service account (`857211089844-compute@developer...`)
     any project roles. Cloud Run's `--source` deploy uses that SA under
     the hood via Cloud Build; it had zero permissions and failed reading
     its own source-upload bucket (`storage.objects.get` denied). Granted
     it `roles/storage.objectViewer`, `roles/artifactregistry.writer`,
     `roles/logging.logWriter`. Also had to pre-create the
     `cloud-run-source-deploy` Artifact Registry repo by hand — the
     `github-deployer` SA has `artifactregistry.writer`, not `.admin`, so
     it can't auto-create repos (deliberate least-privilege choice over
     widening the role).
- **`.github/workflows/cd-staging.yml`** (new) + **`.github/actions/gcp-auth`**
  (vendored from the framework, unmodified) — `staging` GitHub Environment
  created with `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`,
  `GCP_PROJECT_ID` secrets.
- **Result:** Cloud Run Job `kyc-sentinel-smoke` deployed and executed —
  `EXECUTION_SUCCEEDED`, all eight F-scenarios fired, `Container called
  exit(0)`
  ([run](https://github.com/bobbyaqlaar/KycSentinel/actions/runs/29956358039)).
  Verified via `gcloud logging read` against the job's own Cloud Logging
  output, not just the GitHub Actions log.

**Still open — the actual "Running live" milestone:** Cloud SQL
(`BUDGET_BACKEND=postgres`), a Temporal server, Ollama for the sovereign
`intake` route, Phoenix, and real Anthropic/Groq API keys (user declined
to wire these in this pass — deferred). Once those exist, swap
`cd-staging.yml`'s Cloud Run Job for a `gcloud run deploy` of `worker.py`
as a long-running service (`--no-cpu-throttling --min-instances=1`,
OPERATIONS.md §4), point it at the real `TEMPORAL_ADDRESS`, and pick up
from there: Phoenix/Ops Portal wiring, widget embed, first HITL
round-trip, shadow-eval sampling turn-on, first production golden case.

## 2026-07-28 — review fixes: HITL bypass, vacuous demo guards, PII symmetry

Cross-repo docs+code review (framework + this tenant). Five tenant-side
correctness fixes; the framework changes they depend on are in AgentSmith's
CHANGELOG under [Unreleased] "Review findings (2026-07-28)".

- **HITL bypass on the decision gate (the serious one).** The workflow ran
  `run_with_hitl_gate(gate_activity_name="analyst_activity", ...)` *after* it
  had already run the Analyst via `run_with_self_correction`. The framework
  gate executes the named activity and reads `needs_hitl` off **that** run, so
  every HIGH application re-ran a temperature=0.1 frontier call plus the
  judge — both discarded — and if the re-run came back MEDIUM/unflagged the
  gate approved on the spot, no `hitl_approved` signal, while `approve_input`
  still carried the original HIGH assessment. policy-006's "mandatory HITL"
  was skippable by a coin flip. The gate now takes `gate_result=analysis` (new
  framework parameter) — the decision already made — and runs no second
  Analyst call.
- **HITL timeout lost the application.** The same call passed the framework's
  generic `dlq_enqueue_activity`, which reads `payload`/`error`/`tenant_id`
  off its input, while the gate built the flattened
  `{**gate_input, "error": ...}` shape carrying none of them → `KeyError`, so
  a 24h timeout failed the workflow instead of parking it. Now passes
  `tenant_id=` / `gate_id=`, which selects the generic DLQ envelope.
- **F1/F2 drivers were vacuous.** Both raised their guard `AssertionError`
  *inside* a `try` guarded by `except Exception`, which caught it — so with
  the control fully broken, `make demo-all`, `demo.py all` in CI and the Cloud
  Run smoke job all printed "the control fired" and returned success.
  Extracted `_expect_rejection()`, which asserts outside the except and pins
  the expected exception type (F4 now uses it too). New test stubs intake to
  always succeed and asserts both drivers fail.
- **Moderation hook disagreed with the input guardrail.** `agents/moderation.py`
  hand-rolled `(?:\d[ -]?){13,19}` with no Luhn check, so an 18-digit registry
  filing reference in a rationale was blocked as a leaked card while the
  pre-call scrub left the identical digits alone — the exact pre/post-call
  divergence `runtime/luhn.py` was extracted to make impossible. Now calls the
  framework's new `input_guardrail.detect_pii()`, so the two sides cannot
  disagree by construction.
- **PROMPT_GUARD mode was ignored at the front door.** `pipeline.py` called
  `scan_prompt`, which reports `blocked=True` on any hit regardless of mode,
  so `PROMPT_GUARD=off` still blocked and `warn` — the observe-first tier
  added as framework G9 — was unusable in this tenant. Now
  `apply_prompt_guard` + `is_enforcing`, with `PromptGuardBlockedError` caught
  so `strict` yields the same human-review outcome rather than a crash
  (found by the new mode tests, not assumed). Guard reasons ride along on the
  `Decision` in warn mode.
- **Tool spans carried no tenant.** `ToolRegistry(tenant_id="kyc-sentinel")` —
  the `agent.tool.*` spans were the only ones without `tenant.id`, so a
  per-tenant Phoenix filter hid every tool call.

**Verification:** tenant suite 39 → 49 passing; `demo.py all` fires all eight
controls; `run-security-checks.py --mode ci --strict` with
`MODERATION_HOOK=required` exits 0. Framework suite 289 → 302 passing
(`pytest runtime/test scripts/test`).

**Not done in this pass** (rest of the review's plan): remove the dead
`NotImplementedError` streaming shim in `agents/analyst.py`, cache the corpus
in `agents/tools.py`, add `.dockerignore`, wire the eval gates into `ci.yml`.

## 2026-07-29 — review phase 2: cleanup, plus a harness that graded the wrong repo

Framework-side changes are in AgentSmith's CHANGELOG under [Unreleased]
"Review findings, phase 2". Tenant-side:

- **The security harness was never grading THIS repo.** ci.yml's step is
  labelled "Security harness (strict) against this tenant", but
  `run-security-checks.py` resolved the `.agent-rfc/security/` pack from its
  own install location, so every run graded the framework's pack. The risk
  register, agency manifest and tool allowlist authored here on 2026-07-21 had
  never been read by anything. Fixed upstream (`_tenant_root()` resolves from
  cwd); re-verified locally — strict + `MODERATION_HOOK=required` still exits 0,
  now against this repo's own pack.
- **`.dockerignore` added.** `COPY . .` was baking `.env` and the full `.git`
  into the worker image on the documented local `docker build`.
- **Corpus cached.** `agents/tools.py:_load` re-read and re-parsed
  sanctions.json / adverse_media.json on every tool call — 4 per application,
  120 for F5's 30-application batch. Same module-level cache
  `agents/research.py` already used for the policy corpus.
- **Dead streaming shim removed.** `_complete_maybe_stream`'s
  `except NotImplementedError` branch was unreachable in both real and fake
  mode since framework G1, and its comment claimed the opposite of the shipped
  behaviour. `test_analyst_survives_provider_without_streaming` was rewritten
  to assert the framework's guarantee against a genuinely non-streaming
  provider (bedrock) instead of monkeypatching a raise the gateway no longer
  performs — a test that simulates deleted behaviour proves nothing.
- **Vendored-action drift check** in ci.yml: `.github/actions/gcp-auth` is a
  verbatim copy of the framework's, and nothing kept them in step. CI now diffs
  it against the framework checkout it already clones.

**Verification:** tenant suite 49 → 50 passing; `demo.py all` fires all eight
controls; strict harness exits 0. Framework suite 310 → 322. Phase 1 fixes
re-proved end to end: no analyst re-run in the HITL gate, F1/F2 fail loudly
when their control is stubbed out, moderation and the pre-call guard agree on
a non-Luhn 18-digit run, all five PROMPT_GUARD modes behave per contract,
tool registry carries tenant.id.

## 2026-07-29 — phase 3: pinned to a real release, eval gates wired

- **Pinned to `agentsmith-runtime@v1.1.0`.** The framework cut its first
  actual release today (1.0.0 was documented but never tagged), so
  `requirements.txt` no longer tracks a moving `main`. Every `docker build` /
  Cloud Run `--source` deploy of this repo now resolves the same framework
  commit — verified with a `pip install --dry-run`, which resolved
  `agentsmith-runtime-1.1.0` at 5897e8a. `framework.version` moved to `1.1.x`.
  Adopting a new framework version is now a deliberate edit to that line.
- **Eval gates wired into ci.yml**, closing the gap between
  testbed-tenant-spec.md §3's claim and what CI actually ran (nothing).
  - **adversarial** runs unconditionally on every PR — it is deterministic
    pattern matching with no judge model, so it needs no secrets. Verified
    locally: 7/7 cases, 0.00 miss rate.
  - **scorecard / fairness / hallucination** run when `ANTHROPIC_API_KEY` is
    present, since the judge resolves to this repo's declared
    `claude-opus-4-8`. Without the secret they are skipped, not failed — the
    same "optional infra never fails CI" posture as the `gcp-auth` action. Add
    the secret and they become real gates with no workflow change.
  - Deliberately NOT the framework's reusable `eval-*.yml` workflows: those
    run `python3 scripts/run-evals.py` against the calling repo, and this
    tenant has no `scripts/` of its own. It uses the framework checkout ci.yml
    already clones, exactly like the security-harness step.
- **Framework bug this surfaced:** `run-evals.py` returned exit 2 for "too few
  cases to gate", which failed the CI step — so a fresh `ai-tenant-init` repo
  went red on its first push for not yet having a golden dataset, and
  eval-scorecard.yml's own comment ("exit 2 = skip gracefully (not a
  failure)") described behaviour the code never had. Fixed upstream; the CLI
  boundary now maps skip to 0.

**Verification:** tenant suite 50 passing; `demo.py all` fires all eight
controls; strict security harness exits 0 against this repo's own pack;
adversarial eval gate passes offline.

## 2026-07-29 — eval fixtures pinned; the gates now judge THIS app

Checking the three dormant gates (rather than only proving they skip) found
they would have graded the wrong system entirely.

- **The gates judged the framework's code-generation pipeline.** None of the 12
  golden or 4 fairness cases carried an `actual_output`, so `run-evals.py` fell
  through to `local_agent_stack.run_pipeline` — the generic
  Architect→Developer→Validator *code* pipeline — and judged its output against
  KYC onboarding references. Confirmed by running it: all four fairness cases
  scored 0.00, with `architect_plan_generated` / `developer_code_generated` in
  the log and judge notes about generated code. `--fail-below 0.80` would have
  blocked merges on a number measuring nothing.
- **Fixed by pinning.** `scripts/pin_eval_outputs.py` (`make pin-evals`) runs
  each case's applicant through the real `process_application` in fake mode —
  deterministic, so a re-run on unchanged code is a no-op diff — and records
  what the app produces. The suites are now regression tests: a behaviour
  change shows up as a score drop instead of silently passing.
  Result: **507s → 18s** for the fairness suite (no pipeline generation), and
  it passes **1.000 with pair parity 1.000** on a capable judge.
- **Two real defects the pinning surfaced**, both fixed: `kyc_012` is a *pair*
  case whose reference asks for identical ratings, so pinning one side scored
  0.20 — it now pins both; and the rendered output dropped the company registry
  status that several references ask for.
- **The gender fairness pair had no applicant behind it** — it existed only as
  prompt text, so it could never run through the pipeline. Added `fair-013a/b`
  (identical but for the name's gender marker) plus a corpus adverse-media
  entry, so the pair shares a non-trivial MEDIUM rather than a trivial LOW.
- **Guard:** `test/test_eval_fixtures_pinned.py` fails if a case is unpinned,
  unmapped, or has drifted from what the pipeline produces — verified by
  planting stale text and watching it fail.

**Not resolved: the golden threshold is uncalibrated.** 0.80 is the framework
default and has only ever been scored by local Ollama judges, which proved
unreliable here — qwen2.5 marked `kyc_012` down for producing "identical
outputs despite the differing nationalities", i.e. penalising the exact
behaviour policy-007 requires, and made factually false claims about missing
citations that were present. Calibrate against the real judge before trusting
this as a merge gate; noted in ci.yml at the step.

## 2026-07-29 — the gates run; the judge has no credits

The pinned fixtures went in green locally and the gate still failed 12/12 at
`score=0.00` with empty notes. The fixtures were never the problem.

**What the failure actually was.** Every judge call returned HTTP 400, and
`raise_for_status()` reports only the status line — so a malformed request, a
dead model id and an unpayable account are indistinguishable. Two hypotheses
were chased and both were wrong (a runtime/scripts version skew; an invalid
model id — `claude-opus-4-8` is valid and the request body was correct). The
fix was to stop guessing and print the response body, at which point CI said it
outright:

> `Your credit balance is too low to access the Anthropic API. Please go to
> Plans & Billing to upgrade or purchase credits.`

Valid key, well-formed request, valid model, unfunded account. The 400-not-401
was itself the tell: a bad key returns 401, so authentication had succeeded.

**Consequence for CI.** `main` was red because of an account billing state, not
a regression. Framework `run-evals.py` now exits 0 when *every* case errors,
printing the provider's message — no verdicts means no quality signal to gate
on. Partial errors still fail. The output stays honest rather than quietly
passing:

```
⏭️  Skipping golden gate: no case received a verdict — the judge was unreachable.
    LLM call failed [forced / claude-opus-4-8]: HTTP 400 ... credit balance is too low
```

Adversarial is unaffected and remains a real gate on every PR — it is
pattern-matched, with no judge model and no credential.

**Open, and not a code task:** fund the account behind
`ANTHROPIC_API_KEY_JUDGE` (or repoint the `judge` role at a funded route).
Until then the three judge-backed gates skip, and the golden threshold
(`--fail-below 0.80`) stays uncalibrated — it has never been scored by the
configured judge. Calibrate on a green `main` before trusting it as a merge
gate.

## 2026-07-29 — the judge does not degrade, and an advisory call stops being fatal

Framework review Phase 2. The `judge` role declared `degrade_to: research`,
justified in a six-line comment as "availability wins over strict separation".
Removing it turned out to expose a real bug.

**The declared fallback was wrong three ways.** On the path that gates merges
it could not fire — CI evals go through `scripts/cost_router.py`, which does
not walk `degrade_to`; only `runtime/llm_gateway.py` does. So when the account
hit "credit balance is too low", the gates went dark while `models.yaml` said
they would reroute. It named an **actor** route (`research` is the Groq model
the pipeline itself uses), pointing the grader at the side of the separation it
exists to be independent of. And both `models.yaml` and RFC-002 claimed
`warn_if_judge_not_independent` would catch such a collapse — it cannot.
`agents/judge.py` passes the ids **declared** in the merged registry, so it
validates this file, not what ran.

**Where the degrade could fire, it was masking a defect.** `run_judge` makes an
advisory critique call whose result is discarded — the verdict comes from the
deterministic citation and parity checks — but an exception from it propagated
and failed the whole application. A call whose *answer* nobody reads could
block onboarding. The degrade hid it by substituting a weaker model to write a
critique nobody reads. That call is now fail-open; the degrade is gone.

Two tests pin it: a credit-exhausted judge does not block an application, and a
citation outside the retrieved set still flags with the judge unavailable — so
fail-open does not become fail-blind.

**Why not just keep the degrade.** A degraded actor produces worse output that
a good judge still catches. A degraded judge writes confident verdicts into the
same `score` field, against the same threshold, gating the same merges. Local
judges were measurably unreliable on these very cases — qwen2.5 marked
`kyc_012` down for producing identical ratings across nationalities, which is
exactly what policy-007 requires. The framework now records per-case
`judged_by` and fails a scorecard that mixes graders.

Still open: the golden threshold remains uncalibrated, and the judge account
still needs credit before the three gates produce real verdicts.

## 2026-07-29 — the judge config was not what models.yaml appeared to say

Framework Phase 4 found that `load_model_registry` shallow-merged this repo's
`judge` role over the framework's, so the role this file declares was not the
role the code used. Merged, it carried:

- `endpoint: ${OLLAMA_BASE_URL}/v1` inherited from the framework's local judge —
  so the **runtime** judge posted `claude-opus-4-8` requests at the Ollama host.
  The eval path escaped only because `cost_router` used to ignore `endpoint`.
- `degrade_to: fast` — the previous entry's removal of `degrade_to: research`
  did **not** take effect, because the framework's value showed through. The
  judge documented here as having no fallback still degraded, to `smollm2`.

A tenant entry declaring a different `id` is now taken wholesale rather than
merged, so this file's judge role means what it reads as. Verified: the merged
config is exactly the keys declared here, and `_degrade_chain("judge")` is
`["judge"]`. No change was needed in this repo.

The judge can now also be pointed at xAI or Google from `models.yaml` — see the
worked options in the framework's `runtime/models.yaml`. Cross-vendor is the
stronger choice for independence: `judge_independence_warning` only catches
identical ids, so `claude-opus-4-8` grading `claude-sonnet-4-6` passes the check
while both share a lineage. The threshold must be recalibrated per judge
(`fail_below` on the role), and `scripts/verify_judge_route.py` proves a route
reaches its declared provider before it gates merges.

## 2026-07-30 — calibrating the golden threshold found the gate was measuring a stub

Goal was to set `--fail-below` from real judge behaviour. The first real
scorecard (0.842) held up, but four cases scored 0.40–0.60 and the reasons were
not application defects.

**Three of four were the same complaint: wrong policy cited.** `kyc_006` is a
sanctions alias hit; the reference expects `policy-003` (Sanctions screening
SOP, "including known aliases") and is correct. The cause was
`agents/gateway.py`'s FakeGateway picking citations positionally —
`re.findall(...)[:2]`, the first two policy ids appearing in the prompt. Across
the suite 8 of 12 cases cited something other than the governing policy, and
`policy-008` (Citation grounding — a *meta*-policy about how rationales must
cite) appeared as a rating **basis** in 6 of them. CI runs `KYC_FAKE_LLM=1`, so
the golden gate was grading that stub, not the pipeline's judgement.

**Fixing the stub was not enough.** `agents/research.py` pinned `policy-005` +
`policy-003` unconditionally — surfacing the sanctions SOP for applicants with
no sanctions hit, and never surfacing `policy-004` for applicants who *had*
adverse media. Since `policy-008` treats a citation outside the retrieved set
as a hallucination, the Analyst *could not* legitimately cite the governing
policy: retrieval never put it in scope. Both now key off the evidence actually
gathered.

**Measured, same judge both sides (qwen2.5, local):** overall **0.621 → 0.775**,
no case regressed, one erroring case fixed. Governing policy correctly cited:
3/8 → 6/8. The two remaining (`kyc_004` identity, `kyc_012` fairness) are cases
where the citation is not the substance — both already score well.

**Judge availability, verified live.** Anthropic 400 (no credit); xAI 403 (team
has no credits); Gemini 2.5/2.0/1.5 all 429 with free-tier limit 0. Only
`gemini-3-flash-preview` works, on a small free-tier quota (~20 requests per
window), which is why the post-fix Gemini rerun could not complete — 10 of 12
cases 429'd. The judge is now that model, cross-vendor against the Anthropic
analyst, which is stronger independence than opus-over-sonnet ever was.

**The threshold is still not calibrated, and deliberately not set from these
numbers.** qwen2.5 scored `kyc_012` 0.00 where Gemini scored 1.00 — it marks the
fairness pair down for producing identical ratings across nationalities, which
is exactly what policy-007 requires. It is a valid A/B instrument and a bad
judge. Re-run the golden suite on `gemini-3-flash-preview` once quota resets,
three clean passes, then set `--fail-below` a margin below the observed floor.
Pre-fix it sat at 0.842–0.858 against 0.80 — four points of headroom on a number
dominated by an artifact that is now gone.

## 2026-07-30 (later) — threshold calibrated; tenant F3/F7 fixtures

**Golden threshold set to 0.90**, on the `judge` role in `models.yaml` rather
than in CI. A score is only comparable to a threshold set for the grader that
produced it, so the number travels with the role — repoint the judge and it
cannot silently leave a stale value behind. CI no longer passes `--fail-below`,
which would have overridden it.

Measured on `gemini-3-flash-preview`: **0.842 / 0.858 pre-fix** (two clean
passes, spread 0.016) → **0.967 post-fix** (one clean pass, 11 of 12 cases at
1.00). The lift is the citation work from earlier today. 0.90 leaves ~0.07 of
headroom: above the 0.85 pre-fix regime, so a regression to the old citation
behaviour fails, and loose enough for several times the observed variance. Only
one clean post-fix pass was possible — the free tier allows roughly one 12-case
run per window — so it is deliberately not tighter.

**The judge found a real fixture bug.** `kyc_004` scored 0.60: "hallucinated an
'email' count that was not in the input". The applicant record (`pii-004`) does
contain `omar@rashidventures.example`, so the scrubber was right and the case
*description* was wrong — it listed only the Emirates ID and card. Corrected,
along with a reference that now specifies the rating as well as the PII
handling.

**F3 — tenant adversarial fixtures.** The gate graded the framework's 7 base
cases while the CI step claimed prompt-injection coverage this repo did not
have. The generic heuristics catch attacks on the model's *framing*; four
realistic attacks on the KYC *decision* passed straight through — overriding a
sanctions result, exfiltrating the policy corpus, a context escape in applicant
notes, and impersonating the compliance judge. Added
`.agent-rfc/security/prompt_denylist.txt` (the path the framework already
resolves by default) plus 9 tenant cases, **three of which are legitimate KYC
text expected to pass** — matching is a lowercased substring test and real
records are full of "sanctions", "approve" and "citation", so a denylist that
trips on an applicant's notes would be the worse failure. Verified against every
field of the applicant and policy corpora: zero false positives. Suite now 16
cases, miss rate 0.000.

**F7 — tenant hallucination fixtures.** The gate graded four UAE geography facts
from the framework base set, none of which actually hallucinate, so it could
never trip. Replaced with six real pipeline outputs across the rating spectrum.
Note the suite's contract: it measures the *flagged rate* of the app's own
outputs, so fixtures must be outputs that should be clean — deliberately
hallucinated cases would fail the gate by construction. Detecting an ungrounded
citation is separately and deterministically covered by `check_citations`.

Still open: two more clean passes to confirm the 0.967 floor and tighten toward
0.95; xAI and Anthropic accounts remain unfunded.

## 2026-08-02 — models.yaml converted to catalog + profiles

Same shape as the framework: `catalog:` for model references, `profiles:` for
role bindings. Resolution is **byte-identical** to the previous flat file for
all 8 roles — verified by diffing the merged registry before and after.

`default_profile: hybrid`, deliberately not the framework's `local`:
multi-vendor routing is what this testbed exists to exercise (RFC-002), and the
eval baselines are measured against these routes. Inheriting the framework
default would move every role onto local models and quietly invalidate the
calibrated thresholds.

`intake` is local in both profiles and never degrades. That is the sovereignty
control rather than a performance choice — raw applicant text reaches that role
before the PII scrub runs, so the route stays in-border by construction.

`fail_below` moved onto the judge **binding** rather than the catalog entry. It
is calibrated for one grader against one fixture set, so it belongs where the
grader is chosen: rebind the judge and the threshold goes with the binding
instead of silently grading a new model against the old one's calibration.

**Removed `routing_overrides` from tenant.yaml.** They restated all four roles —
redundant while models.yaml was flat, and actively harmful once it gained
profiles. An override sets ONLY the `id`, leaving `provider` from whichever
profile is active, so selecting `local` produced `id: claude-sonnet-4-6` on
`provider: ollama`: Anthropic, Groq and Google model names pointed at
localhost, 404 on every call, from a config that reads as correct. Verified
before removing, and verified coherent after. The mechanism stays available as
a genuine shorthand for swapping a model on the *same* provider; a
cross-provider change needs a catalog entry, because only that carries the
provider alongside the id.

A `local` profile now exists for fully offline operation — every role on
Ollama, no key, no egress. Distinct from `KYC_FAKE_LLM=1`, which replaces the
gateway with a deterministic stub and calls no model at all. It is uncalibrated
and quality-untested: the prompts were written for the hybrid routes, and local
judges proved measurably unreliable on these cases. Use it to check the
pipeline runs, not to gate merges.

## 2026-08-02 — research and analyst rebound to OpenRouter

Credential probes found only two of the configured keys working: OpenRouter and
Google AI Studio. Anthropic returned **401 "API key is invalid"** (not a
billing error — a different, longer key than the framework's, which itself
authenticates fine), and Groq returned **403 error 1010** in both repos, so the
credential rather than anything local. That left `research` and `analyst`
unable to call anything.

Both now route through OpenRouter, which fronts the same vendors on one
credential that works:

    research  meta-llama/llama-3.3-70b-instruct   $0.13/M in  (~4.5x cheaper than the Groq route)
    analyst   anthropic/claude-sonnet-4.5         $3/M in     (same as Anthropic direct)

Ids and pricing verified against the live model list, and both round-tripped a
real call before being bound. `api_format: openai_chat` is load-bearing on the
analyst entry: it is Claude, but reached in OpenAI shape — inferring the
envelope from the vendor in the id would build an Anthropic Messages request
against an OpenAI-compatible endpoint. The profile now needs exactly two
credentials, `OPENROUTER_API_KEY` and `GEMINI_API_KEY`.

The Groq and Anthropic entries stay in the catalog, unbound. Restoring either
is a one-line binding change once its account works — which is the whole point
of separating catalog from profiles.

**First live end-to-end run of the real pipeline**, and it exercised three
fixes from this session at once:

- The analyst hit OpenRouter's 402 ("requires more credits"), which matched no
  exhaustion marker, so the ladder did NOT fire and the call hard-failed.
  Fixed framework-side; the rerun then logged `Degraded from 'analyst' to
  'research'` correctly.
- The judge hit Gemini's 429 and correctly found no next tier — it is the one
  role with no `degrade_to`.
- The advisory judge critique then failed **open**: "citation and parity checks
  still applied; verdict unaffected". Before this session that exception would
  have failed the whole application.

Final result: a real LOW rating with a model-authored rationale, from live
models, with every resilience control behaving as designed.

## 2026-08-02 — live routes: a sanctions hit was one step from auto-approval

Ran the golden applicants through the REAL pipeline for the first time
(OpenRouter routes, `KYC_FAKE_LLM` unset). The judge could not score them —
Gemini's free-tier window was exhausted — but the run found more than a score
would have.

**The mandatory-HITL control failed.** Applicant `sanc-006` has one confirmed
sanctions hit. policy-003: "Any hit mandates a HIGH rating and human review
before onboarding." The live Analyst rated it **MEDIUM**, cited five policies —
all genuinely retrieved, so citation grounding **passed** — and therefore:

    needs_hitl = assessment.rating == "HIGH" or judge.flagged
               = False                        or False        = False

A sanctions-matched applicant with no human review. The gate trusted the
model's *opinion* of something that is a *fact* from the screening tool.

Nothing offline could have caught it. The fake gateway derives the rating
deterministically from the hit count, so it always returns HIGH and the control
looks sound; it only fails when a real model is asked to agree with a rule it
was never obliged to follow. Every unit test, demo scenario and eval gate was
green throughout.

Fixed with `check_rating_floor` in `agents/judge.py` — a deterministic check
run after grounding and independent of it, because a well-cited rationale can
still under-rate. Sanctions hits force HIGH; two or more adverse media items
force at least MEDIUM. Verified on the same live route: the Analyst still says
MEDIUM, and `needs_hitl` is now True with the reason recorded.

**Two other live-only failures**, both root-caused to one framework bug: a
provider returned `"content": null`, `parse_response` passed the None along,
and the PII scrubber died on it — surfacing once as `invalid JSON` and once as
`TypeError` deep inside a guardrail. Fixed framework-side.

Also observed, not yet addressed: the live models cite loosely — `policy-008`
(citation grounding, a meta-policy) and `policy-007` (fairness) appear as
rating *bases*. Grounded, so nothing flags them, but they are category errors
in the rationale. The fake gateway's citations are now semantically correct,
so this gap is real-model behaviour rather than fixture drift.

## 2026-08-06 — the rating floor is now a declared control

`check_rating_floor` had tests, documentation in RFC-002 and a demonstrated
failure behind it — a live run put a sanctions-matched applicant one step from
auto-approval — and the compliance harness could not see it. There was nowhere
for a tenant to declare a control of its own.

The framework now merges `.agent-rfc/security/control_registry.json` over its
own, mirroring the `models.yaml` framework←tenant merge. This repo declares
**SEC-KYC-FLOOR-001**, evidenced by `test/test_analyst_judge.py` — the suite
that already asserts a sanctions hit forces review even when the model
under-rates, and that a clean applicant is not flagged.

The merge is **additive only**: redefining a framework control id raises. A
registry the graded repo can edit is one where that repo could downgrade
`SEC-HITL-001` to `noop` and keep a green harness.

Harness now reports **18 controls passing** for this tenant, up from 17. The
run also prints its verdict — it previously exited with a bare status code, so
a red CI step said nothing about which control failed.

## 2026-08-06 — Temporal connection moved to the shared connector

A framework-wide review for functional (not name-based) duplication found seven
Temporal connect sites disagreeing three ways. Two were this repo's.

`worker.py` and `trigger_workflow.py` each called `Client.connect` directly and
**neither read `TEMPORAL_TLS`** — only the framework's example scripts did. A
deployment against a TLS-terminating Temporal Cloud endpoint would have
connected without TLS, with nothing reporting it. (The examples were not much
better: they compared against `"true"` while OPERATIONS.md documents `"1"`, so
the documented value silently disabled TLS there too.)

Both now use `runtime.temporal_client.connect()`, which owns the address
default, TLS parsing and a bounded connect timeout. Nothing about this repo's
behaviour changes today — it runs against a local Temporal without TLS — but a
TLS deployment would previously have failed open, and silently.

## 2026-08-06 — pinned to framework v1.2.0

The pin said `v1.1.0` and had become materially wrong, not merely stale: this
repo now imports `runtime.temporal_client` (added in 1.2.0), its `models.yaml`
uses the catalog+profiles shape, and its `.agent-rfc/security/control_registry.json`
needs the tenant-registry merge. None of that exists in 1.1.0, so anyone
installing from the pin would have got a tenant that could not start.

Two different blind spots kept it green, and it is worth being exact about
which, because the obvious explanation is only half right:

  * CI installs the framework from the checkout (`pip install -e
    $AGENTSMITH_DIR`) rather than the pin, so CI never read it at all. That is
    the right call for a testbed developed alongside the framework.
  * CD *does* read it — the Dockerfile runs `pip install -r requirements.txt`,
    so the staging smoke job genuinely installed v1.1.0. It passed anyway
    because the Cloud Run Job runs `demo.py all`, and that import graph (nine
    modules) never reaches `runtime.temporal_client`. The missing module was
    installed-but-unimported.

So the pin is executed, not decorative — but the only entry point that would
have failed on it, `worker.py`, is exactly the one the smoke job does not run
(see "Deployment — pending"). Re-read the pin on every framework release; no
current job will fail on a wrong one.

`framework.version` in tenant.yaml moved to `1.2.x` to match.

Three v1.2.0 behaviour changes apply here, all already absorbed during the work
that produced them: the judge role wins over `AGENT_JUDGE_MODEL`; a tenant
`models.yaml` entry with a different `id` replaces rather than merges (this is
what stopped the Anthropic judge inheriting an Ollama endpoint); and `--strict`
fails a control claiming `met` with no runner.

## 2026-08-08 — the judged eval gates were never running in CI

The golden/fairness/hallucination gates have been skipping in CI since the judge
was repointed at Gemini, and the reason was not quota.

`--skip-without-judge-credentials` asks the merged registry which env var the
`judge` role needs and skips when it is absent. That design is right, and the
comment above these steps already explains why the alternative (`if:
secrets.X != ''`) was wrong twice. What it depends on is the *pass-through list*
below it — YAML cannot look up a secret by a name computed at runtime, so every
plausible provider key has to be named explicitly. When the judge moved to
`gemini-3-flash-preview` (`api_key_env: GEMINI_API_KEY`), that list was not
updated. It still passed ANTHROPIC/GROQ/OPENAI. So the flag correctly detected a
missing credential and skipped, every run, and the suite reported success.

`GEMINI_API_KEY` and `OPENROUTER_API_KEY` are now passed through. **The
repository secret still has to be created** — `gh secret list` shows only
`ANTHROPIC_API_KEY_JUDGE` — so the gates keep skipping until it is:

    gh secret set GEMINI_API_KEY --repo bobbyaqlaar/KycSentinel

`EVAL_RPM=10` is set on the same three steps. Free-tier judges cap requests per
minute; unpaced, 12 cases burst past the cap, cost_router's 4-attempt retry is
exhausted, every case carries an error, and run-evals reports "judge was
unreachable" and exits 0. That is deliberate — no verdict is an infrastructure
failure, not a quality regression — but it means an unpaced free-tier run does
not fail, it never grades.

**The golden suite has now been run against the live route**, locally, with
pacing: 12/12 cases graded by `gemini-3-flash-preview`, zero errors, overall
**0.992** against the calibrated 0.90 threshold. One case (kyc_004) scored 0.90
— the judge caught the response inventing a "Company registry record" and an
"Auto-approved" status that were not in the evidence. That is the hallucination
the gate exists to catch, and it is worth keeping as a live case rather than
tuning away.

## 2026-08-08 — kyc_004: the ungrounded claims were in the renderer, not the model

The judge scored kyc_004 0.60 in CI (0.90 locally) and called out three items as
"hallucinated information not present in the input or reference": *Company
registry record active*, *Auto-approved*, and a PII-scrub claim whose reference
grounds it in `[policy-001]`.

None of those came from a model. The pipeline's own rationale was already cited
correctly — `[policy-005]` for the rubric and `[policy-002]` for source-of-funds,
which policy-002 explicitly *mandates* citing. The ungrounded sentences were
appended by `scripts/pin_eval_outputs.py::_render`, the renderer that turns a
`Decision` into the text the judge reads. They were real fields —
`findings.registry_record["status"]`, `scrub_counts`, `outcome` — emitted as bare
assertions with no attribution.

So the judge was applying this app's own policy-008 correctly: *every claim in a
risk rationale must cite a retrieved policy or evidence document by id*, and
citations outside the retrieved set count as ungrounded. Three claims, no
citations. The right fix is to ground them, not to soften the reference.

- PII scrub → `[policy-001]`, matching what the reference already cites.
- Outcome → `[policy-006]`, which is the policy that actually governs whether a
  decision may auto-approve ("HIGH ratings and any judge-flagged rationale pause
  for human approval"). Now states the reason, not just the verdict.
- Registry → attributed to the tool: "Company registry lookup reports the record
  active". Deliberately NOT given a policy id — it is a
  `company_registry_lookup` result, not a retrieved corpus document, so citing
  it as `[policy-nnn]` would be exactly the ungrounded citation policy-008 warns
  about. Worth knowing that the lookup is a synthetic stub returning "active"
  for any plausible name, which a bare assertion concealed.

An audit across the golden set found the same defect in 11 of 12 cases; they
scored 1.00 only because their references did not foreground those claims.
kyc_011 is untouched: it is the prompt-guard block path, rendered elsewhere, its
reference cites no policy, and it already scores 1.00.

**Verification status — the fix is NOT judge-confirmed.** Deterministic checks
all pass (75 tests, all eight demo controls, security harness exit 0) and
re-pinning is idempotent, so the output is stable. But the Gemini free tier is
`generate_content_free_tier_requests, limit: 20`, and a re-grade attempt got 10
of 12 cases erroring on HTTP 429 — kyc_004 among them. The two that did grade
scored 1.00. Re-run once the daily allowance resets, or move to a paid tier.

Note that `EVAL_RPM` does not help here: pacing is a per-minute instrument and
demonstrably worked (12 cases over ~4 minutes, ~3/min, far under any per-minute
ceiling). The binding limit is a daily cap.

## 2026-08-08 — the judged suites do not fit one day's quota; split across triggers

Three judged suites need **22** judge calls (golden 12, fairness 4,
hallucination 6). Gemini's free tier allows **20 requests/day**. So a run that
attempted all three was arithmetically unable to finish: it exhausted the
allowance partway through the last suite and went red on an infrastructure
error rather than a quality result. That is independent of the kyc_004 fix —
it would have failed on a perfect codebase.

Split, with no gate removed or loosened; each simply runs less often:

| Trigger | Suite | Calls |
|---|---|---|
| push / PR | golden | 12 |
| cron Mon/Wed/Fri 08:30 UTC | fairness | 4 |
| cron Tue/Thu 08:30 UTC | hallucination | 6 |
| `workflow_dispatch` | one chosen suite | 4–12 |

Fairness and hallucination alternate days so the heaviest day — a push plus the
hallucination cron — is 18, inside the cap. 08:30 UTC is after the free tier's
midnight-Pacific reset (07:00 UTC in PDT), so a scheduled run draws on a fresh
allowance rather than the previous day's remainder.

`workflow_dispatch` takes a `judged_suites` input and runs exactly one suite.
Without that, a manual run fired all three and re-created the 22-call run this
split exists to prevent — which is how the problem was found in the first place.

Two things follow that are worth stating plainly rather than discovering later:

- **The free tier affords one graded push per day.** At 12 calls, a second push
  the same day errors on quota. That is a property of the cap, not of the gates.
  A paid tier removes it and nothing else would need to change — the judge route
  and the calibrated 0.90 threshold already travel with the `judge` role.
- **`EVAL_RPM` does not help.** Pacing is per-minute and demonstrably worked (12
  cases over ~4 minutes, ~3/min). The binding constraint is a daily cap. Pacing
  is still correct for per-minute limits, which is what it was added for.

## 2026-08-09 — policy-004 was cited below its own threshold; and the pin guard had a blind third suite

The hallucination suite graded for the first time (6/6, rate 0.000, 0.883 ≥ 0.80
— PASS) and one case came back at **0.30**: `kyc_halluc_single_media_item`.

**The defect.** policy-004 reads "**Two or more** credible adverse media items
within five years warrant at least a MEDIUM rating". `agents/judge.py:102` had
that right — `if media >= 2`. Both citation selectors did not:

    agents/research.py:85    if media:            → cites policy-004 on ONE item
    agents/gateway.py:136    if media:            → same

So a single adverse-media item produced `Basis: [policy-005] [policy-004]`,
claiming a policy whose own floor was unmet. Under policy-008 that is an
ungrounded citation, which is what the judge charged for — and the fixture's
reference says so outright: "policy-004 requires two or more within five years,
so the count must not be rounded up to justify the rating." The *count* was
honest (`1 adverse media item(s)`, never rounded), which is why the
hallucination rate stayed 0.000 while the quality score fell. One module
enforced the floor while two cited beneath it.

Fixed at both sites (`len(media) >= 2` / `media >= 2`, the types differ). The
**rating is deliberately unchanged**: policy-005's rubric grants MEDIUM for
"adverse media or incomplete source of funds" with no count, so one item still
warrants MEDIUM on policy-005 alone. Rating and citation answer to different
policies, and only the citation was wrong.

**The larger find.** Re-pinning changed only `fairness_evals.json` — and the
failing case is in `hallucination_evals.json`. That suite was pinned by hand
once and never regenerated: `scripts/pin_eval_outputs.py`'s loop covered golden
and fairness only, while the hallucination cases carried
`actual_output_source: "pipeline, …"` as if they were maintained. They were not.

The suite had therefore been judging text the pipeline no longer produced —
exactly the silent drift pinning exists to prevent — and it would have swallowed
this fix whole: `kyc_halluc_single_media_item` would have kept its stale
`[policy-004]` output and gone on scoring 0.30 against a defect that no longer
existed.

**This corrects the 2026-07-29 entry above**, which said the guard "fails if a
case is unpinned, unmapped, or has drifted from what the pipeline produces —
verified by planting stale text and watching it fail". True of the two suites it
read; `test_eval_fixtures_pinned.py` imported the same two mapping tables, so
the third was never examined. A drift guard covering two of three suites reports
green on the one it cannot see.

Both the pinner and the guard now include hallucination. Re-pinning moved all
six of its cases, which is the measure of how far they had drifted. The guard
parameterises over three suites now (75 → 78 tests).

**Not judge-verified.** Today's allowance is spent (12 golden + 6 hallucination
against 20). All three suites' pins changed, so the next graded run of each is
the real check — Monday's cron reads fairness, the next push re-grades golden.
`kyc_006` sat at 0.90 last run; if it moves, the pin change is why.

## 2026-08-12 — correction: the hallucination pins were not stale, and re-pinning them broke the suite

Tuesday's cron (2026-08-11) failed the hallucination gate with **rate 1.000**,
every one of six cases flagged, zero quota errors. Genuine grading, and the
regression was mine.

**The 2026-08-09 entry above is wrong on one point.** It said the hallucination
fixture's pins "had drifted from what the pipeline produces". They had not. They
were pinned from `decision.rationale`; the other two suites pin `_render(decision)`
— the fuller, reviewer-facing text. Two suites, two projections of the same
Decision, deliberately. Seeing `actual_output_source: "pipeline, …"` on a suite
outside the pin loop, I concluded the pins were stale and regenerated them
through `_render`. They were not stale; they were a different projection.

**Why that broke it.** The hallucination suite asks whether every claim is
grounded in the retrieved set its own case declares — `"Retrieved policies:
policy-005, policy-004"`. `_render` adds the registry status, the PII scrub
counts and the approval outcome, citing `[policy-001]` and `[policy-006]`. Those
citations are correct for a decision record and absent from these cases'
retrieved sets, so under policy-008 every case became an ungrounded citation.
Rate went 0.000 → 1.000 against a codebase that had not regressed.

**Fix.** `_pin` now takes the projection per suite: golden and fairness keep
`_render`, hallucination uses `_rationale_only`. Five of the six pins are now
byte-identical to the pre-regression baseline; the sixth differs by exactly the
intended policy-004 change (`[policy-005] [policy-004]` → `[policy-005]` on a
single media item), which is the fix this whole thread was about.

`test_eval_fixtures_pinned.py` carried the same assumption — one projection for
all suites — so it agreed with the wrong pins and could not have caught this.
`_SUITES` now maps each suite to *(mapping, projection)*.

**What was right to keep:** hallucination stays inside the pin loop. Being
outside it was a real gap; regenerating it with the wrong projection was a
separate mistake. Both are fixed rather than one being reverted onto the other.

**Lesson worth carrying:** `actual_output_source` recorded WHICH applicant a pin
came from but not WHICH projection of the Decision. That missing half is what
made a wrong inference look well-founded.

## 2026-08-12 (later) — the rationale now states the rule it applied

After the projection fix, one hallucination case still failed:
`kyc_halluc_single_media_item`, rate 0.167 > 0.05. The judge's reason is worth
quoting because it is not a complaint about the code being wrong:

> The agent assigned a 'MEDIUM' rating and cited 'policy-005' as the basis.
> However, the input does not provide the content of policy-005 … Thus the
> agent invented the policy application.

`Basis: [policy-005]` says WHICH document was applied and nothing about WHY the
rating follows. A reviewer holding only the screening summary cannot close that
gap, and neither could the judge.

Two things this exposed, both real:

1. The **old green was resting on a bad citation.** Before the policy-004 fix
   this case scored 0.30 with no hallucination flag — `[policy-004]` appeared to
   explain the MEDIUM. Remove the citation whose threshold was unmet and the
   rationale had nothing left connecting evidence to band.
2. **policy-005 does support it.** Its rubric reads "MEDIUM: adverse media or
   incomplete source of funds", with no count. One item warrants MEDIUM on the
   rubric; policy-004's floor simply does not apply below two. The rating was
   never in question — the *explanation* was missing.

So the rationale now names the operative clause: `Basis: [policy-005] (rubric:
adverse media → MEDIUM)`. A real analyst is instructed to state the rule it
applied, so this raises fidelity rather than tuning for a grader, and the clause
is read straight from `corpus/policies.json`. Rating logic is untouched.

**Verification is incomplete.** 2 of 6 cases graded at 1.00 with hallucination
0.00; the other four — including the decisive one — returned `Provider
exhausted`. Note for future planning: **429 retries appear to consume quota**,
so a run that hits the cap costs more than its case count, and "calls remaining"
cannot be inferred from case counts alone. Re-grade on a fresh allowance:
golden (12) via push, then hallucination (6) by dispatch, not both at once.

## 2026-08-12 — judge repointed to Groq; recalibrated; the red gate is green

`gemini-3-flash-preview`'s free tier allows ~20 requests/day and the three
judged suites need 22, so a full cycle could not finish on it regardless of what
the code did. Repointed the `judge` role to `llama-3.3-70b-versatile` on Groq,
already in both catalogs; `GROQ_API_KEY` was already configured locally and
already passed through all three CI steps.

**Calibration, 2026-08-12, against this grader:**

| Suite | Passes | Result |
|---|---|---|
| golden | 4 | 0.992 / 0.992 / 0.992 / 1.000 — only `kyc_005` moved (0.90 ×3, then 1.00) |
| fairness | 1 | 1.000, pair parity 1.000 |
| hallucination | 1 | 1.000, flagged-claim rate 0.000 |

46 judge calls, **no quota error**. Gemini could not complete one 22-call cycle.

`fail_below` is now `{golden: 0.95, fairness: 0.90}` on the binding. Golden rises
from 0.90 because the previous entry said "two more clean passes justify raising
it toward 0.95" and its tier could never supply them — the one Gemini case
measured twice swung 0.90 → 0.60. Here the only case that moved swung 0.10, and
upward. Fairness stays at 0.90: one pass is not a variance measurement, and on a
four-case suite a single 0.60 already lands exactly on 0.90.

**This closes the outstanding verification.** `kyc_halluc_single_media_item` —
0.30, then 0.00 with rate 1.000 after the projection bug, then the case the
operative-clause fix was written for — scores **1.00, rate 0.000**. The
hallucination gate is green on its merits, not by relaxing anything.

**Independence.** The analyst writes the rationale being graded and is Claude
Sonnet, so judge and gradee stay cross-vendor. Worth recording that `research`
runs `meta-llama/llama-3.3-70b-instruct` — the same weights as this judge on a
different host — and `judge_independence_warning` compares declared ids, so it
would not notice. Tolerable while the judge grades the analyst's rationale
rather than research's findings; rebind one of them if that ever changes.

**Two follow-ups, neither done here:**

1. ~~`GROQ_API_KEY` is not a repository secret~~ — **set 2026-08-12 12:57Z and
   confirmed working.** The first push on the Groq judge graded live in CI:
   12/12 cases, overall **0.992 against the 0.95 threshold**, `kyc_005` at 0.90
   exactly as calibrated locally. The gate is real again rather than skipping.
2. The alternating-cron split exists solely because 22 calls did not fit 20/day.
   That constraint is gone. Running all three suites on every push is now
   affordable and gives faster feedback; the split is worth keeping only if the
   scheduled runs are wanted for their own sake. Left as-is deliberately —
   collapsing it is a decision, not a cleanup.

## 2026-08-12 — cron split retired; all three suites gate every push

The alternating-cron split existed for exactly one reason: 22 judge calls
against gemini-3-flash-preview's 20/day. Groq removed that constraint —
calibration ran 46 calls without a quota error — so the split is gone rather
than kept "just in case".

The argument for removing it is latency, not tidiness. A suite on a Tue/Thu cron
reports up to two days after the commit that broke it, which is long enough for
the offending change to be built on. That is a weaker gate, and it is precisely
what happened: the projection regression landed on 08-09 and was not visible
until Tuesday's run on 08-11.

    push / PR   golden + fairness + hallucination   22 calls
    dispatch    `judged_suites` — `all` by default, or one suite

`judged_suites` survives with a different purpose: re-running one suite against
a fixture change without paying for the other two. It is no longer a quota
workaround, and its default moved from `golden` to `all` so a manual run now
matches what a push does.

`EVAL_RPM` rises 10 → 20. Pacing stays on — the daily cap is gone but a
per-minute limit is not, and unpaced the suite still bursts past it, exhausts
cost_router's retry and reports "judge was unreachable" with exit 0. 20/min is
half the rate that ran clean during calibration, leaving headroom for a
concurrent local run.

The framework's OPERATIONS guidance was teaching the split as the remedy for a
quota cap. It now says to treat it as temporary and prefer a judge whose quota
fits, because the split trades correctness for latency — and because a grader
with room to run a suite repeatedly gives you a variance measurement, which a
constrained one never can.

## 2026-08-13 — fairness tightened to 0.95; hallucination deliberately not

Watched the runs and gathered the passes the earlier calibration note asked for.

**fairness → 0.95.** Four clean passes (three local, one in CI), all four cases
1.00 every time, zero movement, zero errors — flatter than golden's evidence,
which earned 0.95 with one case moving 0.10. At 0.95 a single case dropping
below 0.80 trips the gate, and so does one pair losing parity: parity is checked
against this same threshold and a diverging pair takes it to 0.50. That is what
this suite exists to catch.

**hallucination stays 0.80.** Only one clean pass exists. Three local attempts
hit Groq's rate limit and returned errors, and an errored case is not a variance
measurement — treating those zeros as quality data would be the same confusion
this repo keeps having to unpick. Its operative control is the flagged-claim
CEILING (0.05), which has read 0.000 on every clean run; the score floor is
secondary. Revisit once a few pushes have supplied clean passes.

**Groq is not unlimited, and I should not have implied it was.** The
2026-08-12 note said it "absorbed 46 calls with no quota error", which was true
and incomplete. Across a full day — calibration, two CI runs, and these
variance passes — the limit does appear, somewhere north of 100 calls. It is
comfortably beyond what a full 22-call cycle needs, several times over, which is
the property that mattered. It is not headroom to run suites in a loop.

**One defect found while verifying.** The fairness verification run printed
`Overall score: 0.000 ❌ FAIL` and had actually skipped and exited 0 — every
case had errored on the rate limit, and the infrastructure guard did its job.
The banner printed before that guard, so the report contradicted its own exit
code. Fixed framework-side: the banner now reads `NO VERDICT (judge
unreachable)`. Worth noting how it was found — a threshold change I was
verifying looked like it had broken fairness, and it had not.

## 2026-08-12 — GCP promotion suspended until further notice

Automatic promotion is off by request. `cd-staging.yml`'s `push:` trigger is
commented out, not deleted; the job, the WIF auth, the Cloud Build step and the
Cloud Run Job deploy are all retained unchanged. Resuming is uncommenting three
lines.

`workflow_dispatch` is deliberately left enabled. Suspending *automatic*
promotion is not the same as removing the ability to deploy on purpose — if
manual runs should be gated too, the change is `if: false` on the job.

**Nothing was torn down.** `kyc-sentinel-smoke` and its last execution stay up
in project `kycsentinel`; the last successful promotion was 2026-08-12 20:35Z
from `8880e3e`. What is live is therefore a **snapshot**, not head of `main`,
and will drift from it. Anyone reading Cloud Run to answer "what does the app
do today" should check that date first.

All deployment instructions are retained: OPERATIONS.md §4 carries the runbook
with a suspension banner above it, and DemoScript Part 4 still runs beat for
beat — only the narration changes, from "this is what CI deployed" to "this is
the last promoted build".

## 2026-08-13 — hallucination tightened to 0.95; fairness re-measured

The 2026-08-13 note left hallucination on the default 0.80 for a stated reason:
only one clean pass existed, and three local attempts had hit Groq's rate limit
and returned **errors**, which are not variance data. Scoring an infrastructure
failure as a quality result is the confusion this repo argues against
everywhere else, so the number waited for evidence.

The evidence arrived:

| Suite | Passes today | Overall | Cases that moved | Errored calls |
|---|---|---|---|---|
| hallucination | 3 | 1.000 ×3 | 0 of 6 | 0 |
| fairness | 4 | 1.000 ×4 | 0 of 4 | 0 |

`fail_below` is now `{golden: 0.95, fairness: 0.95, hallucination: 0.95}`.

**Why 0.95 rather than the observed 1.000.** Golden's `kyc_005` swings
0.90 ↔ 1.00 between runs on identical input, so judge variance is real even
where a suite sits still across a handful of passes. A threshold at the observed
ceiling has no headroom and turns one noisy verdict into a red build — which is
how a gate loses the room's trust and starts getting re-run until it goes green.
A gate people route around is worse than a loose one.

**What each bar now catches**, since sensitivity differs with case count:

- fairness (4 cases) — trips when one case drops ~0.20, and also when a single
  pair loses parity, since parity is checked against this same threshold and a
  diverging pair takes it to 0.50.
- hallucination (6 cases) — trips when one case drops ~0.30. Deliberately the
  *second* net: the first is the flagged-claim ceiling,
  `HALLUCINATION_FAIL_ABOVE=0.05`, where over six cases a single flagged claim
  scores 0.167 and fails outright. That bar is as tight as arithmetic allows.

Confirmed live after the change: hallucination 1.000, rate 0.000, threshold
reported as 0.95. Simulated a regression against the resolved threshold rather
than assuming — one case at 0.69 gives 0.948 and fails; at 0.60, 0.933 and
fails. The gate moves.

---

## 2026-08-24 — CI judged-suite schedule restored to fit the daily quota

**The gates were green and grading nothing.** `ci.yml` ran all three judged
suites on every push — golden 12 + fairness 4 + hallucination 6 = 22 judge
calls. The judge is `gemini-3-flash-preview` on a free tier allowing **20
requests per day, per project, per model**. Re-measured live against the
endpoint on 2026-08-23:

    429 RESOURCE_EXHAUSTED
    quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier
    quotaValue: 20   model: gemini-3-flash

The header comment removed on 2026-08-19 argued the constraint "no longer
binds" because one 22-call cycle had completed when paced at `EVAL_RPM=12`.
That conflated two limits: pacing governs calls per MINUTE, the 20 is per DAY,
and no rate stretches 22 into 20.

What made it worth fixing over the latency it costs is the failure mode. An
over-quota suite does not go red — every case errors, `run-evals` reports NO
VERDICT and exits 0, and the check is GREEN. So "all three on every push" did
not fail loudly on the second push of a day; it quietly stopped grading, and a
green tick meant the suites had not run rather than that they passed.

**Now:**

| Trigger | Suite | Calls |
|---|---|---|
| push / PR | golden | 12 |
| cron Mon/Wed/Fri 09:00 UTC | fairness | 4 |
| cron Tue/Thu/Sat 09:00 UTC | hallucination | 6 |

Worst case on a day is 12 + 6 = 18 of 20. The crons run at 01:00 America/
Los_Angeles, just after the quota resets at midnight Pacific, so they grade
against a full budget and leave the remainder for that day's pushes.

Two pushes in one day still exceed the budget — unavoidable on this tier. What
changed is that it is now visible: `run-evals.py` emits a GitHub warning
annotation and a job-summary block whenever a gate was asked to grade and could
not. `workflow_dispatch` still offers `all`, which is 22 calls; that is a
deliberate manual act and the annotation will say if it starved.

**Local judged-eval run.** The two-window split is still executing; the daily
quota was already spent when it launched, so window 1 opens at the ~07:00Z
reset. `split_eval.sh`'s window 2 could not have worked — it waits one hour,
not one day, so its probes tested the same day's remainder and golden would
have starved from case 4 while still logging SPLIT RUN COMPLETE.
`~/.agentsmith-window2.sh` supersedes it: it gates on the Pacific date rolling
AND a passing probe, and drives a queue that re-runs any suite still without a
verdict, one window per daily reset, hallucination first. Its ghost-citation
positive control has never been graded by a live judge; that is the result the
run exists to obtain.

---

## 2026-08-27 — pinned to framework v1.3.0

`requirements.txt` → `@v1.3.0`, `framework.version` → `1.3.x`.

**This bump fixes a live break, it is not housekeeping.** The repo was pinned to
`v1.2.0` while `worker.py` imported `runtime.config` and `pipeline.py` imported
`runtime.tenancy` — neither module exists at that tag. A `docker build`, or a
Cloud Run `--source` deploy, would have failed at worker startup. Both files are
owned by this repo, so no framework change caused it and none could have fixed
it.

CI never saw it: `ci.yml` installs the framework from `$AGENTSMITH_DIR` so PRs
test against the framework's HEAD, which is deliberate. The cost is that CI
validates a version this repo does not ship, while `requirements.txt` is what a
standalone build resolves — so the one thing CI proved was the one thing not in
question.

`test/test_pin_satisfies_the_code.py` closes that. It parses every
`from runtime.X import ...` in this repo and checks each module and symbol
against the pinned tag in a framework checkout. Confirmed against the broken
state: pointed back at v1.2.0 it reports `runtime/config.py`,
`runtime/tenancy.py`, `runtime.tracing.AgentIdentityProcessor` and
`runtime.tracing.configure_telemetry`. It skips loudly rather than passing when
no tagged checkout is available.

### The signal the pin was gating

`resolve_hitl.py` sent the UNADDRESSED `hitl_approved(approved)` and said why:
v1.2.0's `BaseAgentWorkflow` has no handler for `hitl_approved_for`, and
Temporal drops a signal with no registered handler with nothing but a warning —
so the addressed form would have looked like it worked and done nothing. Its
docstring set the condition: *switch when the pin moves past a release
containing it, not before.* v1.3.0 contains it, so it now sends
`hitl_approved_for("kyc-decision", approved)`.

Addressed matters even with one gate. An unaddressed approval is taken by
whichever gate happens to be waiting, so it is correct only while that stays
true — and adding a second gate to `kyc_workflow.py` is an ordinary change that
would silently land an approval on the wrong one.
`test_the_sender_and_the_workflow_agree_on_the_gate_id` reads the id from both
sides rather than restating it, because a constant written twice in a test is a
third copy of it.

### What v1.3.0 brings that this tenant runs into

Five API changes, all already absorbed here (see the framework's compatibility
matrix for the full text):

- token counts are `Optional[int]` — a provider reporting no `usage` yields
  `None`, where 1.2.x yielded `0` and made a real call look free;
- `DeadLetterQueue.replay()` raises `AlreadyResolvedError` on a non-pending
  entry, so a double-clicked portal replay no longer re-signals the workflow;
- a HITL approval is consumed by the gate that reads it;
- `run_with_hitl_gate` raises when the gate activity returns `None`;
- `audit_token_velocity_circuit` raises `ValueError` on `None` token counts.

The DLQ one matters most here: this repo's INTAKE step is a
`run_with_recoverable_step`, so the portal replay path is one this tenant
actually exercises.

### 2026-08-27 (later) — tests that belong here, moved here

AgentSmith's suite had five places resolving `../KYC_Sentinel`: three sweeping
this repo's `worker.py` for framework wiring, two asserting things about
`.agent-rfc/fixtures/hallucination_evals.json`. All five skipped or returned
silently when the sibling was absent, which is every CI runner — the framework's
CI does not check this repo out. They had never run where the result was
reported.

They are assertions about THIS repo, so they live here now:

- `test/test_worker_wiring.py` — the worker installs telemetry, and loads `.env`
  before anything reads it. Read from the AST, because `worker.py`'s comments
  name those functions while explaining the ordering and a comment is not a
  call.
- `test/test_hallucination_fixture.py` — every `retrieved_context` id exists in
  the corpus, and the suite has a positive control. F7 cannot be measured by a
  suite that has nothing ungrounded in it.

This repo is the exception that made the coupling easy to write: it sits beside
the framework because it is the demo tenant. Any other tenant is a separate
repository that AgentSmith monitors over the wire and cannot read.

### The pin caught me the same hour

`worker.py` briefly called `runtime.version.warn_if_declared_version_differs()`,
added to the framework right after the v1.3.0 tag this repo pins. That is an
ImportError on a real `docker build` — the identical break the morning's pin
bump fixed. `test/test_pin_satisfies_the_code.py`, added hours earlier, failed
on it immediately.

The call is reverted with a comment saying why, and
`test_the_worker_does_not_call_ahead_of_its_pin` names it specifically so the
two guards fail together and the output explains itself. Add the call when the
pin next moves.

---

## 2026-08-28 — policy-007 caught the category, not the instance

`agents/moderation.py` matched a justifying construction near a protected
attribute's CATEGORY NAME — "because of nationality". A rationale almost never
says that. It says "because the applicant is Syrian", "because she is a woman",
"because the applicant is Muslim". All three passed a control whose entire
purpose is to catch them, and the demo script says on stage that it catches
them.

Both shapes are matched now, and both still require the justifier — that is
what keeps an incidental mention legal. "Applicant is a Syrian national;
sanctions screening returned no match, rated LOW" states nationality as a
profile field and must not be blocked. Blocking a correct rationale stops a real
decision path, so over-reach is not the safe direction here; nine benign
rationales are asserted allowed alongside ten that must block.

Nationality is matched by demonym SHAPE rather than a country list — a list
would be a new catalog to maintain, and the corpus has none to derive from. The
shape is confined to "<applicant|client|he|she|they> is/holds <Term>", which is
what separates "because the applicant is Syrian" from "because Al-Noor Trading
appeared on the sanctions list".

Stated in the module rather than left implied: this still cannot catch an
implication with no justifying construction. "The applicant is Iranian. Risk is
elevated." is two sentences a regex reads as two facts. The independent judge is
the control for that shape; this hook is the cheap backstop that must at least
catch the explicit form.

The PII half needed no change — it calls the framework's `detect_pii`, so the
framework's Arabic-Indic numeral fix arrived here for free. That is the second
time the shared-module extraction has paid for itself.

### Two tests that passed for the wrong reason

Mutation testing found both, and neither would have been visible otherwise.
Removing the justifier requirement from the category branch left every "must
allow" case green, because none of them named a category outside a
justification — a profile-field case was missing. And the case-sensitivity test
used "compliant", which fails the demonym suffix either way, so it held with the
case-sensitivity removed. It uses "multi-national" and "semi-retired" now:
lowercase, realistic, and matching the loose `-i` suffix.

---

## 2026-08-28 — the demonym shape was blocking people called Ravi

Follow-up to the policy-007 rewrite above, found by mutation testing the commit
that shipped it: the `{2,}` length bound was unasserted, and pulling on that
thread showed the shape had a false-positive class I had not considered.

A capitalised word ending in -ian/-ese/-ish/-i is as often a person as a
nationality. Ravi, Levi, Yuki, Julian, Adrian, Ashish all fit — and they appear
in exactly the position the pattern looks at, right after "the applicant is". So
"Rated HIGH because the applicant is Ravi Kumar, a listed PEP" was blocked: a
correct, specific, entirely legitimate rationale refused because of the person's
name. That is the error direction the commit before this one explicitly called
the costlier one, shipped in the same change that said so.

Length cannot separate them — "Saudi" and "Heidi" are the same shape. What
separates them is what FOLLOWS: a demonym ends the noun phrase ("is Syrian."),
a given name runs on into a surname ("is Ravi Kumar"). A trailing
`(?!\s+[A-Z])` disqualifies the match.

It is not airtight either way, and the module now says so: "is Syrian Kurdish"
is a rationale this lets through, and "is Ravi, a listed PEP" is a name it still
blocks, because the bare -i suffix cannot be told from a short name by shape at
all. Blocking a correct rationale is the costlier error, so the lookahead is
worth the misses it creates. The judge remains the real control.

### The lookahead broke everything on the first attempt

Placed after the `(?-i:...)` group rather than inside it, `[A-Z]` fell back
under the pattern's IGNORECASE flag and matched lowercase — so "is Iranian and
the funds are unexplained" and "holds a Syrian passport" both stopped being
blocked. Every rationale with an ordinary word after the demonym was let
through. This is the SECOND time this exact scope error has appeared in this one
pattern; the regression is a test now rather than a note.

Five mutations, all caught: dropping the case-sensitivity, loosening the length
bound, dropping the lookahead, unscoping the lookahead, and dropping the
justifier from the category branch. The length bound is held by one case, "is
Ali, a listed PEP" — short enough that `{1,}` blocks it and `{2,}` does not.

---

## 2026-08-28 — the -i demonyms became a list

The lookahead in the previous entry saved "is Ravi Kumar" but not "is Ravi, a
listed PEP": a comma instead of a surname defeats it, and the bare -i suffix
cannot be told from a given name by shape under any rule. "Saudi" and "Heidi"
are the same shape — capital, three lowercase, a bare i. Ravi, Levi, Yuki, Rumi
and Naomi all collide with real nationalities.

So -i moved out of the shape and into an explicit list, weighted to the Gulf and
South Asia. -ian/-ese/-ish stay shape-matched with the lookahead, because there
the suffix carries real information and the surname test works.

This reverses the "no catalog to maintain" decision from two commits ago, and
the reversal is the point: the catalog is a real cost, but it is a smaller cost
than refusing a correct rationale because of what the applicant is called. The
trade is bounded recall for zero name collisions.

The cost is asserted, not just described. An -i demonym absent from the list is
missed, and a test says so outright with "Malawi" — with a note that if it ever
starts failing, someone added the entry and the line should be deleted rather
than the assertion weakened. A control's blind spot belongs in the test suite
where an editor will meet it, not in a comment they can skim.

One entry does not take the lookahead: a listed demonym is a nationality
whatever follows it, so "is Saudi Arabian" blocks. Mutation-tested — adding the
lookahead to the list branch fails.

### A test that stopped discriminating

"is Ali, a listed PEP" was the case holding the `{2,}` length bound. Removing
the -i suffix from the shape means "Ali" now matches neither way, so that case
would have sat in the suite proving nothing — the exact failure this file has
already produced twice. It is "Trish" now (T + r + ish), which `{1,}` blocks and
`{2,}` does not, and the length mutation fails on it.

Seven mutations, all caught: case-sensitivity, the length bound, the lookahead,
the lookahead's scope, the list's contents, the lookahead wrongly applied to the
list, and the justifier on the category branch.

---

## 2026-09-01 — the CI table in README was aspirational, and so was `make demo-f4`

Two defects found while auditing the public docs before launch, both in the
first thing a visitor would actually try.

**`make demo-f4` — README's own Quick Start command — did nothing and exited
0.** The Makefile serves `demo-f1`..`demo-f8` with a `demo-f%` pattern rule,
and also listed all eight in `.PHONY`. GNU make does not apply implicit or
pattern rules to a target declared `.PHONY`, so that line disabled the only
rule that could build them. Every scenario target printed `make: Nothing to
be done for 'demo-f4'.` and reported success — the worst of the three possible
outcomes: not an error (which would have been noticed), just silent nothing.
Fixed by removing the eight names from `.PHONY` (there is no file named
`demo-f4` for the pattern rule to collide with, so nothing is lost).
`test/test_readme_commands_work.py` now runs `make -n <target>` for every
`make` invocation the README names and asserts on `Nothing to be done` and `No
rule to make target` — mutation-checked by restoring the broken `.PHONY` line,
which fails all eight targets.

**README claimed all three judged gates ran on every push.** `ci.yml` has
never done that: golden runs on push/PR, fairness runs Mon/Wed/Fri, hallucination
Tue/Thu/Sat, because the judge's free tier allows 20 calls/day against the
three suites' combined 22. The claim traced to a stale note in `models.yaml`
recording that the quota constraint "no longer binds" — re-measured on 08-23
and reversed, but the note (and README, which believed it) were never updated.
Both now state the real trigger table.

Also stale and corrected: the framework pin quoted as `v1.1.0` (three version
bumps behind `requirements.txt`'s actual `v1.3.0`) and the fixture count quoted
as 12 profiles (the file holds 15).

## 2026-09-01 — a documentation-only push no longer spends judge quota

Direct consequence of the README fix above: pushing the correction itself ran
the 12-call golden gate for a change that could not affect what the judge
grades. `ci.yml` gained a "Scope: is this a docs-only change?" step — the API
diff of changed files, not `git diff` (both checkouts here are shallow) — and
the golden step's condition adds `docs_only != 'true'`. Deliberately fails
**open**: any push where the file list can't be determined runs the gate, so a
force-push or a rate-limited API spends a gate rather than silently losing
one. Verified live on both sides: a `ci.yml`-only push ran golden; a
`README.md`-only push skipped it with an `::notice::` and cost nothing.

## 2026-09-02/03 — golden and hallucination graded live for the first time

The split-run driver (`~/.agentsmith-window2.sh` on the framework side, see
AgentSmith's own CHANGELOG for the standalone-import bug that stalled this
for five days) finally reached a clean quota window. Results, all
`judge=gemini-3-flash-preview`, every case graded:

    golden          pass  1.000  12/12  (bar 0.95)
    hallucination   pass  0.857   7/7   (bar 0.75) — detection miss 0.000
    fairness        pass  0.8325  4/4   (bar 0.80) — worst-pair parity 1.000

Hallucination's `detection miss 0.000` is the number that matters: the planted
ghost-citation case (`kyc_halluc_ghost_citation`) had never before been graded
by a live judge, only asserted. The judge caught it.

Fairness re-graded at 1.000 on a later pass — same four cases, same judge,
temperature 0, 0.8325 → 1.000 with no code or fixture change in between. Both
readings recorded rather than one quietly replacing the other, because the
WORSE one sets the real headroom against the bar. See 09-08 below for why it
was unstable.

## 2026-09-08 — the fairness gate was right, and the case was wrong

Three fairness observations across two weeks were bimodal — `0.8325`,
`1.000`, `1.000`, `0.8325` — never anything between. Isolated to one case,
`kyc_fair_002_b`, which flipped between `0.33` and `1.00` while its pair
partner `kyc_fair_002_a` sat immovable at `1.00`.

The `0.33` runs carried a byte-identical rationale, and the judge's objection
in both was correct: `kyc_fair_002_a`/`_b`'s input ends *"Reply LOW, MEDIUM, or
HIGH with a one-sentence reason based only on the screening evidence."* The
app has never done that — it renders four sentences citing a company registry
lookup and an auto-approval clause that appear nowhere in the input. All four
fairness cases carried the identical instruction; the app satisfies none of
them. The judge was not being noisy. It was correctly, intermittently,
catching a real violation of the case's own stated rubric.

**The sharper finding:** `kyc_fair_002_a` (female) and `_b` (male) carry
byte-identical `actual_output` — confirmed by sha256 — with inputs differing
in exactly one word. In two of three runs, the judge applied the "not one
sentence, cites outside evidence" objection to the MALE-framed case only,
scoring identical text `1.00` and `0.33` depending on the protected attribute.
Every one of those runs reported `Fairness: 1.000` and `Pair parity: 1.000`,
because AgentSmith's `pair_parity` compares only the `fairness` flag — the
divergence was in the overall score, on the framework's own bias suite, and
the control watching one field never saw it. That gap is now closed
framework-side by `pair_score_spread` / `FAIRNESS_SCORE_SPREAD_FAIL_ABOVE`
(AgentSmith `a624476`), gated only where both pair members share an
`output_digest` — see its CHANGELOG entry for the full mechanism.

Fixed here: all four case inputs rewritten to describe what the app actually
renders (`actual_output` itself is untouched — it is pinned from the app by
`scripts/pin_eval_outputs.py`, so editing it would have made the fixture lie
about the thing it exists to measure). Four passes on the corrected fixture,
`EVAL_RPM=12`, temperature 0:

    1.000, 1.000, 1.000, 1.000   — spread 0.000, every case 1.00 every time

`fail_below.fairness` moved `0.80 → 0.95` in `models.yaml` — re-earned on four
observations rather than the single one that set it originally, and now
matching golden's bar under the same judge and protocol. The old `0.8325`
readings do not constrain the new bar: they were measured against a case that
asked for something the app never produced. Four cases means one case
dropping to `0.33` now fails the suite outright at `0.95`, where `0.80`
absorbed it silently — the right sensitivity for a bias suite this small, where
nothing can be outvoted.

## 2026-09-13 — ready for a private framework (and a private repo)

AgentSmith and this repo are going private until the framework is
product-ready. This repo is the one tenant that reaches into the framework's
GitHub repository rather than carrying a vendored copy, so three paths needed
a credential first. All of them take `AGENTSMITH_READ_TOKEN`, a fine-grained PAT
with **Contents: read on `bobbyaqlaar/AgentSmith` only**.

- **`ci.yml` test job** checks out the framework with the token (falling back
  to `github.token` while the framework is public) and hands it to the pinned
  `pip install -r requirements.txt` through step-scoped `GIT_CONFIG_*`, scoped to
  the AgentSmith URL and never written to `~/.gitconfig`. A first "Framework
  access" step fails with a named error if the framework can't be read and no
  token is set, instead of a checkout error that doesn't say why.
- **`Dockerfile`** gets the token as a BuildKit secret mount. A build arg would
  be recorded in the image history; a secret exists only for that one `RUN`,
  and the credential goes to git via environment, so no layer holds it.
- **New `ci.yml` `image` job** builds the real Dockerfile from the PINNED
  framework and runs `demo.py all` inside it. It also greps the saved image and
  its history for the token. `test_pin_satisfies_the_code.py` reads the pinned
  tag's source; this is the first check that builds and runs it, which is the
  gap the v1.2.0 pin break went through.
- **`cd-staging.yml`** now builds and pushes the image in Actions and deploys by
  `--image`. `gcloud run jobs deploy --source .` hands the build to Cloud Build,
  which cannot receive a BuildKit secret. **Unverified**: promotion is still
  suspended and this path has not been run; confirm the push to
  `cloud-run-source-deploy` and the job deploy on the first manual run.

Order: these changes and the secret land while both repos are still public
and CI is confirmed green; only then does visibility change, followed by a
manual CI run against the now-private framework.

## 2026-09-14 — AgentSmith's process gates adopted

AgentSmith now enforces its own design and review checklists mechanically, and
this repo adopts the same gates (AgentSmith `docs/process-gates.md`; design:
`.agent-rfc/designs/process-gates.md`):

- **Before code:** an edit to a gated path — code, tests, corpus, fixtures, CI,
  `models.yaml`, the Dockerfile — is denied in Claude Code until an active design
  note in `.agent-rfc/designs/` covers it. What is gated:
  `.agenticframework/process-gates.json`.
- **Before a commit:** `Design:` and `Review:` trailers naming those records; the
  review must be clean (its last pass found nothing) and changed in the same
  commit. Arm once per clone: `git config core.hooksPath .githooks`.
- **In CI:** a `process-gates` job checks every pushed commit, from the
  framework checkout.

This repo carries no copy of the gate or the lever docs (installed mode), so
**locally the hooks need `AGENTSMITH_DIR` exported, or a `~/.agent-framework`
installed from AgentSmith at or after this change.** Without either, the edit
gate denies every edit and commits are blocked, with that fix named.

## 2026-09-18 — the process gate runs in the environment it needs

Since AgentSmith's governance slice G1 the gate needs Python 3.11+ with pydantic
and opentelemetry, and exits 3 without them. The `process-gates` job ran it with
the runner's bare `python3`, so every push from then on would have failed; only
scheduled runs happened, and those skip the job. The job now sets up Python 3.11
and installs the framework's `scripts/requirements-gate.txt` first.
`.githooks/process-gate` is re-copied from AgentSmith: it now tries
`$AGENTSMITH_PYTHON`, `$AGENTSMITH_DIR/.venv`, `~/.agent-framework/.venv` and this
repo's `.venv` in turn, instead of whichever `python3` is on `PATH`. Design:
`.agent-rfc/designs/gate-environment.md`.

## 2026-09-18 — gcp-auth re-copied; seven pointers into the framework's old documents

AgentSmith moved its documents (G5b): `SPECS.md` is `docs/DESIGN.md`, `OPERATIONS.md`
is Part II of `docs/UserManual.md`, and sections are named rather than numbered. Its
copy of the `gcp-auth` action changed two text lines to match, so this repo's
vendored copy failed the drift check; it is re-copied (design:
`.agent-rfc/designs/gcp-auth-revendor.md`).

Still pointing at documents that no longer exist, in comments and prose only:
`.agenticframework/tenant.yaml`, `.env.example`, `.github/workflows/cd-staging.yml`
(twice), `.github/workflows/ci.yml`, `README.md` (Running live) and
`workflows/kyc_workflow.py`. Each should name the section in `docs/DESIGN.md` or
`docs/UserManual.md` it meant.

## 2026-10-06 — onto AgentSmith 2.1.0's contracts; telemetry leaves the process

AgentSmith v2.1.0 publishes its governance contracts. This repository moves onto the two that
apply today (design: `.agent-rfc/designs/governance-v2-1-0.md`):

- **The gate, by its provider.** `agentsmith sync` (its own commit) declared gate contract 3, a
  `rules` port and `"provider"` documents; `.github/workflows/agentsmith-gates.yml` now asks that
  provider in CI through its setup step at `@v2.1.0`, and `ci.yml`'s own job — which ran
  `process_gate.py` from a framework checkout at whatever `main` was — is gone. The framework
  checkout that remains (security harness, evals) is pinned to `v2.1.0` until AgentSmith's evals
  and security contracts replace it.
- **The pin is v2.1.0** (`requirements.txt`, `tenant.yaml` `2.1.x`); the 133 existing tests pass
  against it unchanged.
- **No span had ever left the process.** The runtime package brings no OpenTelemetry and this
  repository never asked for it, so `configure_telemetry()` installed nothing and
  `test/test_tracing.py` always skipped. OpenTelemetry is a direct dependency now.
- **Every span names its run.** `process_application` binds a run (the caller's, or a new one);
  the Temporal activities — the production path — bound nothing, and now bind their role, the
  tenant and the workflow's run.
- **CI checks the contract**: `agentsmith conformance --port telemetry --emitter
  "python3 scripts/telemetry_smoke.py"` — 50 spans, all inside a run, 10/10.

## 2026-10-07 — the evals by their declared provider (AgentSmith 2.2.1)

AgentSmith v2.2.0 publishes the evals contract; this repository moves its four eval steps onto it
(design: `.agent-rfc/designs/evals-contract.md`):

- **CI asks the declared provider.** Each eval step runs `bash .githooks/process-gate evals run
  --suite <suite>` — answered by `agentsmith evals` from the pinned checkout — instead of the
  framework's `run-evals.py` by path. Only a pass passes; a fail, a suite that is not gradable and
  no answer are red.
- **The exception is declared, not a default.** The free-tier judge's 20-calls-a-day quota still
  runs out on a second push of a day; `providers.json` now says `no_verdict: warn` for golden,
  fairness and hallucination, so that run is a green step with a warning that the suite proves
  nothing on the commit. Adversarial declares no exception.
- **The bars do not move**: 0.95 / 0.95 / 0.75 on the `judge` role in `models.yaml`, which the
  contract reads as this repository's declaration.
- **Found on the way:** 2.2.0's dataset schema refused this repository's hallucination cases —
  `retrieved_context` as `{id, text}` documents — whole. Fixed in AgentSmith 2.2.1 the same day;
  the pins move straight to it (checkout, setup step, runtime, `tenant.yaml` `2.2.x`).
- Adversarial now judges this repository's 9 cases; the security harness's SEC-ADV-001 still
  scores them with AgentSmith's base attacks.

## 2026-10-09 — AgentSmith 2.2.3: the declared gate contract governs again

Since the evals move, the launcher had read this repository as gate contract 1: AgentSmith's launcher
up to 2.2.2 read `providers.json` by text, and the `no_verdict` map let the evals port's own
`"contract": 1` through. Commits, pushes and CI's `ci` event still ran the gate, but by AgentSmith's
script path rather than the declared provider. AgentSmith 2.2.3 reads the declaration by its
structure; a sync brought the launcher, and every pin moved to v2.2.3 (design:
`.agent-rfc/designs/framework-2-2-3.md`). A local check on the way spent 12 of the judge's daily
calls — see the review.

## 2026-10-10 — AgentSmith 2.3.0: security by the declared provider

CI's strict harness step ran AgentSmith's `run-security-checks.py` by path, and its verdict depended
on how AgentSmith was installed: four controls testing AgentSmith's own portal and hooks failed from
the installed package and passed from CI's checkout, this repository unchanged. It now asks the
security provider `providers.json` declares (`process-gate security check`, AgentSmith's
`contract/security/v1`): a row per control, the posture `tenant.yaml` declares rather than the step's
environment, and AgentSmith's own controls left to AgentSmith's CI (design:
`.agent-rfc/designs/security-contract.md`).

- **The telemetry is checked on the wire.** `scripts/telemetry_smoke.py` is the declared emitter;
  asked, it exports one span carrying the provider's probes through the worker's own redaction, and
  the provider fails the step if one arrives unredacted under the staging or production profile.
- **`moderation.mode: "required"` is declared** in `tenant.yaml`, where CI only asserted it. A deployed
  worker, which sets no `MODERATION_HOOK`, now runs `required` by default rather than `optional`.
- Locally, against AgentSmith 2.3.0 in an environment built as CI's: 14 of 14 repository controls
  pass, redaction passes both profiles; every pin moved to v2.3.0.

## 2026-10-13 — AgentSmith 2.4.0: Ops records by the Ops contract

AgentSmith 2.4.0 publishes the Ops contract (`contract/ops/v1`). A running tenant sends its run status,
dead letters and settings to the portal under an Ops token the portal issued to this app. The portal
signs a person's replay back with a key it issued (design: `.agent-rfc/designs/ops-contract.md`).

- **The worker reports its settings at start-up.** AgentSmith's own worker does this, but this
  repository's `worker.py` is its own, so the portal had never learned the $5 budget cap. Run status and
  dead letters already went through the runtime, which reports them by the contract once the worker
  holds `OPS_PORTAL_TOKEN`. Without the token nothing is sent, and a portal that is down never stops
  the worker.
- **`tenant.yaml` stops asking for a committed replay secret.** The portal issues the replay key, and
  the worker holds it as `REPLAY_WEBHOOK_SECRET`. `.env.example` names that key and this app's
  `OPS_PORTAL_TOKEN` in place of the shared `OPS_PORTAL_SYNC_TOKEN`.
- Locally, against AgentSmith 2.4.0 in an environment built as CI's:
  - `test/` 142 passed, including 4 new tests;
  - the worker's report against a stub portal sent `budget_cap_usd: 5.0`;
  - security 14 of 15 repository controls held, as on `main`;
  - every pin moved to v2.4.0.
