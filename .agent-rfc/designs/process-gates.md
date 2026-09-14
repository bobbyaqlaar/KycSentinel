---
status: active
scope:
  - .agenticframework/process-gates.json
  - .githooks/**
  - .claude/settings.json
  - .github/workflows/ci.yml
---
# Adopt AgentSmith's process gates in this repository

## Problem

Nothing makes a change here consult AgentSmith's design and review checklists
before or after it is built. AgentSmith found the same gap in itself on
2026-09-14 (its `.agent-rfc/designs/process-gates.md`) and now enforces
design-before-code and review-before-merge with process gates that are
configurable per repository (`.agent-rfc/designs/process-gates-tenants.md`
there). This repo is an installed-mode tenant: it pins `agentsmith-runtime`,
carries no copy of the framework's scripts or lever docs, and its CI runs
framework tools from a checkout at `$AGENTSMITH_DIR`.

## Approach

Adopt them as an installed-mode tenant, following AgentSmith's
`docs/process-gates.md` § Rolling out to a tenant:

- **Config** `.agenticframework/process-gates.json`. Gated: `agents/`,
  `workflows/`, `test/`, `scripts/`, `corpus/`, `fixtures/`, `.github/`,
  `.githooks/`, `.agenticframework/`, root `*.py`, `models.yaml`,
  `requirements.txt`, `pytest.ini`, `Makefile`, `Dockerfile`, `.dockerignore`,
  `.env.example`, `.claude/settings.json`. Not gated: Markdown and `.agent-rfc/`.
  Levers and design checklist: `@framework/` — read beside the framework that
  runs the gate. No CHANGELOG rule: `DEVLOG.md` is a working log, not release
  notes, and a rule forcing an entry per push would turn it into one.
- **No vendored script.** `.githooks/process-gate` finds `process_gate.py` in
  `$AGENTSMITH_DIR` or `~/.agent-framework`; without either, the edit gate denies
  and the commit is blocked, with the fix named.
- **Hooks** `.githooks/commit-msg` and `.githooks/process-gate` copied verbatim
  from AgentSmith; `.claude/settings.json` gets the same three hooks. This clone
  had no git hooks installed, so arming `.githooks` replaces nothing.
- **CI** a `process-gates` job in `ci.yml` that checks out the framework with
  `AGENTSMITH_READ_TOKEN`, exactly as the `test` job does, and runs its
  `scripts/process_gate.py` over each pushed range. Push and pull request only:
  a scheduled or dispatched run has no pushed range to check.

## Levers

- `declared-vs-enforced` — AgentSmith's checklists apply to this tenant and nothing read them here; the gates are the reader.
- `minimal-host-dependency` — local gates need `$AGENTSMITH_DIR` or a current `~/.agent-framework`; the launcher's failure names that, and it fails closed.
- `two-owners-two-cadences` — the gate script comes from the framework CI checks out (its `main`), the same way the security harness does; the gate's inputs here (config, records) are this repo's.
- `implemented-not-invoked` — the CI job and the arming step land with this change, and the first push runs the gate on this commit.
- `environment-parity` — CI and the local hook run the same framework script over the same records.
