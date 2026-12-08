# Lanes and models (as run)

| Work | Issue / PR | Mode | Model | Why this size |
|---|---|---|---|---|
| Planning, board, scaffold, contract, integration, review fixes, releases | #1 #5 #21 / #30 #44 #46 | inline (WP-Builder) | claude-opus-5-5 | Cross-cutting judgement |
| Lane A ingest | #12 / #33 | delegated session, own worktree | claude-sonnet-5-5 | Story-sized, well specified |
| Lane B dbt models | #15 / #36 | delegated session, own worktree | claude-sonnet-5-5 | Story-sized, well specified |
| Lane C replayer + compaction | #18 / #34 | delegated session, own worktree | claude-sonnet-5-5 | Story-sized, pure functions |
| Synthetic data generator | #8 / #35 | subagent, own worktree | claude-haiku-5-5 | Task-sized, mechanical |
| Monitors as metrics | #24 / #39 | subagent, own worktree | claude-haiku-5-5 | Task-sized |
| Container + KIND manifests | #25 / #40 | subagent, own worktree | claude-sonnet-5-5 (planned Haiku) | Upgraded: infra next to a production kube context needed more care |
| Sequence diagrams | #28 / #32 | subagent, read-only | claude-sonnet-5-5 | Task-sized writing from the contract |
| Justfile → scripts | #45 | delegated session, own worktree | claude-sonnet-5-5 | Kenny asked for a separate session |
| Fallback reviewers (first pass) | #33–#36, #39, #40 | subagent, has not seen the lane | claude-opus-5-5 | Independent read |
| Re-reviewers and late reviewers | #34 #36 #39 #40 #41 #43 #44 #45 #46 | subagent / workflow, new to the PR | claude-sonnet-5-5, claude-opus-5-5 | Delta checks, timeboxed |
| Demo deck | — | delegated session | claude-opus-5-5 | Writing, not committed to the repo |
