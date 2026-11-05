# Review — the library imports as `agentsmith` (AgentSmith 4.0.0)

Design: `.agent-rfc/designs/agentsmith-4.md`. Owner request, 2026-11-03: rename the package and move this repository.
The framework sync went first, as `agentsmith sync` printed it, commit `e8a4140`.

**Built evidence,** in a Python 3.11 environment built from this `requirements.txt`, so `agentsmith-runtime` 4.0.0 came from
the release tag: `pytest test/` 141 passed, 1 skipped, the same as on 3.0.0; `test/test_pin_satisfies_the_code.py` with
`AGENTSMITH_DIR` on a 4.0.0 tree, 3 passed; `demo.py all` fires every control; `import runtime` fails there.

## Pass 1 — findings: 3

1. **The first sweep missed `agents/_framework.py`** (`docs-match-behaviour`). Its pattern depended on `\b`, which this `git grep`
   did not honour, and that file names the package as the bare string `"runtime"`. It is how a script finds the library, so the
   sibling-checkout path would have stopped working with no failure in CI. **Fix:** a whole-word sweep; the file looks for
   `agentsmith`. Every remaining `runtime` was then read: prose, or a sentence about the past.
2. **`test/test_pin_satisfies_the_code.py` still scanned for `runtime.` imports and `runtime/` paths** (`test-the-contract`). Left so,
   it would find no imports. **Fix:** the scan and the paths name `agentsmith`. Its 3 tests pass with a 4.0.0 tree.
3. **The gate refused that test's empty `except SyntaxError`,** older than this change (`when-the-fallback-fails`). A tag that would not
   parse read as every name missing, which hides the cause. **Fix:** the handler goes, so the parse error itself fails the test.

## Pass 2 — findings: 0

- **Every pin says 4:** a sweep for `v3.0`, `3.0.x` and `^3` finds only the README's licence line.
- **`agentsmith-sync.yml` is absent here,** so 4.0.0's sync-workflow break does not apply. The launcher's only change is a comment.
- **`gcp-auth` at `v4.0.0`** is what the design says; the secrets it receives are unchanged. It is not exercised until staging deploys.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] n/a — names and pins
Group 2 · Quality / safety            [x] checked — pytest test/ 141 passed, 1 skipped, and demo.py all with every control firing, against the package the pin installs
Group 3 · Architecture / hygiene      [x] checked — one framework release at every pin
Group 4 · Process                     [x] checked — design before the change; the framework sync as its own commit
Group 5 · Intuitive UI                [x] n/a — no screen or control; demo.py prints one corrected path
Group 6 · Signal integrity            [x] checked — the pin test scans the new name and fails if it finds too few imports
Group 7 · Auth & session integrity    [x] checked — the same GCP secrets passed by name; no secret committed

Tests added/updated:      test/test_pin_satisfies_the_code.py reads the new paths
Mutation-checked:          n/a here — AgentSmith's own suites at v4.0.0
Gates run:                 pytest test/ and demo.py all as above; rules check (allow, 11 absent); the process gate on these commits
```
