---
name: commit-full
description: Closing commit for a PR, run by WP-Builder only. Records decisions, writes the CHANGELOG entry, updates .ruler/PROJECT_REFERENCE.md (current state only), bumps the version once, runs ruler apply, and verifies tests. Use for "commit-full", "commit", "release", "ship", "close the PR". For checkpoints use commit-quick.
---

# Full commit (closing a PR)

Checklist:
```
- [ ] 1 Decisions recorded (or none)
- [ ] 2 Status reviewed, every path accounted for
- [ ] 3 CHANGELOG entry
- [ ] 4 PROJECT_REFERENCE current state updated
- [ ] 5 Version bumped once
- [ ] 6 ruler apply; generated files committed
- [ ] 7 Commit; verify tests and budget
```

## 1. Decisions
Review the PR and the conversation for decisions about architecture, contract, scope or trade-offs.
- New: copy `docs/decisions/TEMPLATE.md` to `docs/decisions/NNNN-slug.md` (next number), status `decided` only if Kenny decided it, else `draft`.
- Changed: edit the record; superseded ones point to their replacement.
- Add or update the line in `docs/decisions/INDEX.md`.
- Not a decision: bug fixes, implementation detail, obvious choices.
Name the record in the commit body: `Decision: docs/decisions/NNNN-slug.md`.

## 2. Status
`git status --porcelain`, `git diff --stat origin/main...HEAD`, `git log --oneline origin/main..HEAD`.
Must be on the PR branch. Classify every path as part of this PR or not; foreign paths are not staged and are reported.
Do not squash pushed commits. Never rewrite history on a pushed branch.

## 3. CHANGELOG.md
Prepend `## <new version> — <title> (YYYY-MM-DD)`: what changed, why, how verified (numbers you measured), decision links.
Newest first. If the PR will not merge yet, head it `Unreleased on <branch>` and retitle at the bump.

## 4. .ruler/PROJECT_REFERENCE.md
Current state only. Replace, never append history. Update: the "Verified as of" line, the version table, the
"What exists" rows this PR changes, and "Key decisions" only for a decision that constrains work outside its own area.
Delete or correct anything this PR made untrue. Keep it under 120 lines.

## 5. Version
One bump per merged PR. Edit `version` in `pyproject.toml`:
- minor (0.1.0 -> 0.2.0) for a PR that adds capability; patch for fix-only or docs-only PRs.
- major or 1.0.0: ask Kenny first, always.
Then `uv lock` so the lockfile records the version.
No tag on the branch. After Kenny merges, propose a tag `v<version>` on the merge commit; tag only when he agrees.

## 6. Ruler
`just ruler-apply`, then `git status --porcelain AGENTS.md CLAUDE.md`: commit the regenerated files with this change.
Check sources are committable: `git check-ignore -v .ruler/*.md` must print nothing.

## 7. Commit and verify
```sh
git add <explicit paths>
git commit -m "<type>(<scope>): <subject> (v<version>)" -m "- bullet" -m "Decision: docs/decisions/NNNN-slug.md" -m "Refs #<issue>"
just ci
git log --oneline -3
```
Push the branch. Never push to `main`, never force-push, never `--amend` after a hook failure: fix and make a new commit.
Report: version, CHANGELOG title, decisions touched, test result as measured.
