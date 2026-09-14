# Review — adopt AgentSmith's process gates

Design: `.agent-rfc/designs/process-gates.md`. Reviewed against AgentSmith's
`docs/review-levers.md` (this repo's `levers_doc` is `@framework/`).

Built evidence: in this clone, with `AGENTSMITH_DIR` pointing at an AgentSmith
checkout, `pre-edit` denies `worker.py` (no design covers it) and allows
`.github/workflows/ci.yml` (this design does); with no `AGENTSMITH_DIR` and this
Mac's stale `~/.agent-framework`, the launcher fails closed and names the fix.
`.githooks/` is byte-identical to AgentSmith's; `ci.yml` parses with
`process-gates` as its first job.

## Pass 1 — findings: 1

- `minimal-host-dependency` — with no framework found, the launcher denies EVERY
  edit, not only gated ones: it cannot read the config without the script. On
  this Mac that is today's state, so the next Claude Code session here would be
  unable to edit anything, including Markdown, with only the deny message to go
  on. Not changed — failing open would let gated edits through whenever the
  framework is missing, and the message names the fix — but it is now stated in
  DEVLOG.md where a developer here will look, with the two ways to satisfy it.

## Pass 2 — findings: 0

Re-read the gated list against `git ls-files` (every root file that is code or
build configuration is gated; `README.md`, `DEVLOG.md`, `LICENSE`, `.gitignore`
and `.agent-rfc/` are not), the CI job against the `test` job's framework
checkout (same repository, token and path), and the settings hooks against
AgentSmith's. The commit that lands this is checked by the hook it installs.
