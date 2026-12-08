# War stories (what went wrong, what we changed)

Short notes from the build, for the reader who wants to know how the agents behaved under pressure.

| # | What happened | Caught by | What changed |
|---|---|---|---|
| 1 | Issues were created before the design was approved. | Human check | Design approved before PR 1; issues kept, edited in place. |
| 2 | A ruler run committed `.bak` files. | WP-Builder, on review of its own commit | Removed in a new commit; `*.bak` ignored. |
| 3 | The generator could not run (`No module named datagen`): no build step puts `src/` on the path. | Generator subagent reported it instead of editing a file it did not own | WP-Builder fixed the `justfile`; a rule on declaring such commits is proposed in #43 (decision 0004). |
| 4 | WP-Builder edited a lane file on local `main` after a failed branch switch. | WP-Builder, before commit | Reverted; edits now made in the owning worktree. |
| 5 | A CI edit put `: ` in a plain YAML scalar, so GitHub rejected the workflow and CI silently did not run on two pushes. | WP-Builder, from the PR's failed run | Block scalar; the workflow YAML is parsed before each CI change. |
| 6 | The redactor ate dates and amounts while missing 16-digit cards; the fix then let international phone numbers through. | Fallback reviewer, then external review | Tests first for each case; #42 deferred PO Box and IBAN. |
| 7 | Python sorted turns by a second-truncated string while dbt used the real timestamp. | Fallback reviewer of Lane C | Ordered by the real `event_ts`; tie and sub-second tests. |
| 8 | dbt quietly read fixture rows when the real table was missing, and all tests stayed green. | Fallback reviewer of Lane B | The default reads the real table and fails loudly; CI opts into fixtures. |
| 9 | The KIND recipes took the kube context from an environment variable while the machine's current context was production. | Fallback reviewer of #40 | The context is derived from the kind cluster name; a guard runs on every recipe. |
| 10 | Review latency: reviews arrived late or after merge. | Human decision | A fallback reviewer after 10 minutes; late reviews forward-fixed (#43); `to:reviewer` kept on for late reviews. |
