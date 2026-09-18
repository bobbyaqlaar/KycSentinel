# Review — re-copy the vendored gcp-auth action

Design: `.agent-rfc/designs/gcp-auth-revendor.md`. Reviewed against AgentSmith's
`docs/review-levers.md` (this repo's `levers_doc` is `@framework/`).

**Built evidence (2026-09-18):** the `test` job on `548a38a` failed at "Vendored composite actions
match the framework", on exactly two lines of `action.yml` — a comment and an `echo` that
AgentSmith's G5b migration repointed from `OPERATIONS.md §4` to the manual's section. After the <!-- xref: example -->
copy, `diff -r` between the two `gcp-auth` directories (the job's own comparison) prints nothing.

## Pass 1 — findings: 0

Every lever over the diff: two text lines, no step, input or output changed. Considered and
declined:

- Fixing the other pointers this repo carries into AgentSmith's pre-migration documents
  (`SPECS.md §23` in `tenant.yaml`, `OPERATIONS.md §0`/`§4` in `.env.example`, `cd-staging.yml`, <!-- xref: example -->
  `ci.yml` and `README.md`, `SPECS.md §25` in `workflows/kyc_workflow.py`). They are dead, but <!-- xref: example -->
  they are comments and prose, nothing checks them, and they belong to a pass over this repo's
  documentation, not to a CI fix. Recorded in `DEVLOG.md`.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session

Tests added/updated:      none — the job's drift check is the test
Mutation-checked:          n/a — a copied file
Fixtures re-pinned:        none
Gates run locally:         `diff -r` of the two gcp-auth directories (clean)
Declared gaps:             seven pointers into AgentSmith's pre-migration documents remain,
                          in comments and prose — DEVLOG.md
```
