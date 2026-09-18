---
status: done
scope:
  - .github/actions/gcp-auth/action.yml
---
# Re-copy the vendored gcp-auth action

## Problem

`.github/actions/gcp-auth` is a verbatim copy of AgentSmith's, and the `test` job diffs the two
("Vendored composite actions match the framework"). AgentSmith's documentation migration
(G5b, 2026-09-18) rewrote two lines of that action: a comment and an `echo` pointed at
`OPERATIONS.md §4`, a file that no longer exists, and now name the section in
`docs/UserManual.md`. The copy here still has the old text, so the drift check fails on every
push since — first seen on `548a38a`, the push that fixed the process-gates job.

The two differing lines are a comment and a message printed when GCP auth is not configured;
the action's behaviour is identical.

## Approach

Copy AgentSmith's `.github/actions/gcp-auth/action.yml` over this one, byte for byte, and confirm
with `diff -r` — the same comparison the job runs.

## Pillars

- P1 applies — this note precedes the change: `.agent-rfc/designs/gcp-auth-revendor.md`.
- P2 n/a — no dependency changes; the action's steps are unchanged.
- P3 n/a — no runtime path.
- P4 applies — the `test` job's drift check in `.github/workflows/ci.yml` is the test; it failed on `548a38a` and must pass on this push.
- P7 n/a — no application code.
- P8 n/a — no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — no model calls.
- P11 n/a — no untrusted input.
- P12 applies — the action handles GCP credentials; only a comment and a printed message change in `.github/actions/gcp-auth/action.yml`, not how a credential is read.
- P13 applies — the drift check caught a real drift and stays as it is; the copy is brought back in line instead.
- P14 applies — the copy is byte-identical to AgentSmith's `.github/actions/gcp-auth/action.yml` after this change.
- P15 n/a — no signal changes meaning.
- P16 n/a — no failure path changes.

## Deviations

none

## Dependencies

None added.

## Levers

- `pin-unremovable-duplicates` — the copy cannot be removed (a composite action is referenced by path in this repo), so it is re-copied and the diff pins it.
- `grep-for-siblings` — the same migration changed text other tenants copy; this repo's other vendored file, `.githooks/`, was re-copied in the previous change.
