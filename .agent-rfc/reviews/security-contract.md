# Review — security-contract

Design: `.agent-rfc/designs/security-contract.md`

## Pass 1 — findings: 2

- **The declaration changes a deployed worker's default.** No workflow here sets `MODERATION_HOOK`,
  so a deployed worker ran moderation `optional`. Declaring `moderation.mode: "required"` makes it
  `required` there too — the posture CI has asserted since 2026-07-21. With the hook declared and
  importable the classifier is the same; an image where it fails to load now refuses outputs instead
  of passing them unmoderated. Kept, and recorded in the design.
- **`.env.example` contradicted the declaration.** It set `MODERATION_HOOK=optional`, which a copied
  `.env` would have used to override `required` locally. The line now says where the mode is
  declared and that setting it here overrides that.

## Pass 2 — findings: 0

The CI step asks the declared provider through the launcher after "Install deps", so `python3` is the
job's interpreter with this repository's dependencies and the pinned runtime; its posture variables
and `pip install jsonschema` are gone; the evidence uploads. `providers.json` names the emitter the
telemetry step already runs; the smoke script plants the probes only when asked, through the
providers `configure_telemetry()` installs, and the telemetry conformance is unchanged. Every pin
names v2.3.0.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked — the emitter is the existing smoke script; one probe branch
Group 2 · Quality / safety            [x] checked — test/ 138 passed (136 before, plus the probe tests) in an environment built as CI's (the pin test against v2.3.0); the provider's check passes 14/14 repository controls, redaction passes both profiles
Group 3 · Architecture / hygiene      [x] checked — one framework release everywhere; the posture CI checks is the one tenant.yaml declares
Group 4 · Process                     [x] checked — design before the change; sync in its own vouched commit; DEVLOG entry
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — only the provider's pass passes the step; a clean wire counts only when the probe span arrived
Group 7 · Auth & session integrity    [x] checked — the probes are not credentials; the provider strips the collector credential for its loopback run

Tests added/updated:      test/test_telemetry_smoke_probes.py — the probe span when asked, none when not
Mutation-checked:          n/a here — AgentSmith's security_contract suite 11/11
Gates run:                 test/ (138 passed); process-gate security check (pass, 14/14) and security redaction --environment production (pass) with the job's environment rebuilt locally; telemetry conformance (10/10); declared-contract (3)
```
