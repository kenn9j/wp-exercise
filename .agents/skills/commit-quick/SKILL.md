---
name: commit-quick
description: Fast checkpoint commit on a branch, grouped by meaning. No version bump, no tag, no decision record, no CHANGELOG or PROJECT_REFERENCE edit, no ruler apply. Use for "quick commit", "wip commit", "checkpoint", and for every lane commit (tests first, then implementation). For closing a PR use commit-full.
---

# Quick commit

## 1. Status
Run `git status --porcelain`, `git diff --stat`, `git log --oneline -5`, `git rev-parse --abbrev-ref HEAD`.
- You must be on a branch, never `main`, never detached.
- Account for every path. A path outside your lane's directory (see AGENTS.md ownership table) is not yours: do not stage it; report it.

## 2. Group by meaning
One unit of meaning per commit. Stage explicit paths: `git add <paths>`. Never `git add -A` unless every changed path is yours.
In a lane, tests and implementation are separate commits, tests first:
`test(<lane>): <what the tests pin>` then `feat(<lane>): <what it does>`.
Do not split what belongs together (a function and its test fix in the same change).

## 3. Message
Conventional Commits: `<type>(<scope>): <subject>`, imperative, no version prefix.
Types: feat, fix, refactor, test, docs, chore, wip. Scope: lane-a, lane-b, lane-c, contract, datagen, integration, docs.
Body optional: at most 3 bullets. End with `Refs #<issue>`.

## 4. Commit and verify
```sh
git add <paths>
git commit -m "<type>(<scope>): <subject>" -m "- bullet" -m "Refs #<issue>"
git log --oneline -3
```
Push your branch when asked or when opening the PR. Never push to `main`, never force-push, never amend a pushed commit.

## Do not
Bump the version, tag, write decision records, edit CHANGELOG.md or `.ruler/`, run `ruler apply`. Those are commit-full.
