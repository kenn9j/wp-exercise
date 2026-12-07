# 0003 Agent context from .ruler; commit-quick and commit-full skills

Status: decided (Kenny, 10:33)
Date: 2026-12-08. Decided by: Kenny

Context: lanes and subagents start with no memory of the project; commits, decisions and versions must stay consistent across them.
Decision: `.ruler/AGENTS.md` and `.ruler/PROJECT_REFERENCE.md` are the sources; `just ruler-apply` generates the root `AGENTS.md` and `CLAUDE.md`, which are tracked so a fresh clone has full context. PROJECT_REFERENCE holds current state only (history in `CHANGELOG.md`). Skills in `.agents/skills/` (linked from `.claude/skills`): `commit-quick` for checkpoints and all lane commits; `commit-full` for the closing commit of each PR (decision record, CHANGELOG, PROJECT_REFERENCE, one version bump, ruler apply), run by WP-Builder only.
Rejected: no PROJECT_REFERENCE in the first slice (the prep plan); overridden by Kenny so every agent has a current-state map.
Consequence: CI enforces byte budgets on both sources and the generated AGENTS.md.
