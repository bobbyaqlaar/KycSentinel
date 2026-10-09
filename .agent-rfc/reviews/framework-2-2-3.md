# Review — framework-2-2-3

Design: `.agent-rfc/designs/framework-2-2-3.md`

## Pass 1 — findings: 1

- **A local check spent the judge's quota.** To keep the judge off, the golden step was run with
  `GEMINI_API_KEY` blanked in the shell — but since AgentSmith 2.2.2 a credential this repository's
  `.env` declares wins over the shell, so the run called `gemini-3-flash-preview` for all 12 cases
  (pass, 2026-10-09) and used 12 of the day's 20 free-tier calls. Recorded here; a CI golden run later
  the same day may answer no verdict and warn, as declared. A run meant to stay keyless needs a
  checkout without the `.env`, not a blank export.

## Pass 2 — findings: 0

The sync commit holds the 2.2.3 launcher and its manifest only; `declared-contract` answers 3 with the
`no_verdict` map in place (1 before). Every pin names v2.2.3 — the checkout, both setup references,
the runtime. The eval steps, bars and warnings are unchanged.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] n/a — pins only
Group 2 · Quality / safety            [x] checked — test/ 136 passed against v2.2.3 (the pin test against the tag); adversarial and golden through the launcher pass
Group 3 · Architecture / hygiene      [x] checked — one framework release everywhere
Group 4 · Process                     [x] checked — design before the pins moved; sync in its own vouched commit; DEVLOG entry
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — the contract the declaration states is the one the launcher reads
Group 7 · Auth & session integrity    [x] n/a — no credential handling changes

Tests added/updated:      none — the launcher's reading is held by AgentSmith's tests
Mutation-checked:          n/a — pins; AgentSmith's launcher_declaration suite 3/3
Gates run:                 test/ (136 passed); declared-contract (3); two eval steps through the launcher
```
