# 0004 WP-Builder commits on lane branches are allowed for its own files, and are declared

Status: draft (proposed by WP-Builder from Grace's review of #35; Kenny to decide)
Date: 2026-12-08. Decided by: WP-Builder

Context: Grace's review of #35 read commit `862c80e` (justfile PYTHONPATH fix) as a lane editing a WP-Builder file, because the PR body said the justfile was untouched. The commit was WP-Builder's own, made on the lane branch to unblock `just gen`.
Decision: WP-Builder may commit its own files (`justfile`, `.gitignore`, CI, version, `.ruler/`, CHANGELOG) onto a lane branch when a lane is blocked on them. Such commits use the scope `integration` or `release`, and the PR body must name them under "Agent and model" and "Rejected or corrected". `.gitignore` is added to WP-Builder's files.
Rejected: reverting `862c80e` and re-landing it in the integration PR (Grace's proposed fix): `main` already has it; a revert would break `just gen` on main for no gain in safety.
Consequence: AGENTS.md hard rule 8; PR bodies are the record and must match the commits on the branch.
