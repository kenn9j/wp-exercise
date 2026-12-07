# Lanes and models

| Work | Issue | Mode | Model | Why this size |
|---|---|---|---|---|
| Planning, board, scaffold, contract, integration | #1 #5 #21 | inline (WP-Builder) | claude-opus-5-5 | Cross-cutting judgement |
| Lane A ingest | #12 | delegated session, own worktree | claude-sonnet-5-5 | Story-sized, well specified |
| Lane B dbt models | #15 | delegated session, own worktree | claude-sonnet-5-5 | Story-sized, well specified |
| Lane C replayer + compaction | #18 | delegated session, own worktree | claude-sonnet-5-5 | Story-sized, pure functions |
| Synthetic data generator | #8 | subagent | claude-haiku-5-5 | Task-sized, mechanical |
| Monitors as metrics | #24 | subagent | claude-haiku-5-5 | Task-sized |
| Container + KIND manifests | #25 | subagent | claude-haiku-5-5 | Task-sized, boilerplate |
| Fallback reviewer | #27 | subagent, has not seen the lane | claude-opus-5-5 | Independent read |
