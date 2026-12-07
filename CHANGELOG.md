# Changelog

Newest first. One entry per merged PR, written by skill `commit-full`. Unmerged work is headed `Unreleased on <branch>`.

## 0.1.0 — Scaffold, procedural layer and contract (2026-12-08)
- Procedural layer: AGENTS.md generated from `.ruler/`, project reference, skills (tests-first, commit-quick, commit-full), lanes and models, justfile, CI with 65% coverage gate and AGENTS budget.
- Contract v1: `TurnEvent`, DDL, `Source` protocol, memory types, intent rules CSV, 10 fixture lines, expected results for every table.
- Decisions: 0001 DuckDB + dbt with file replay; 0002 convergence contract; 0003 agent context from .ruler and commit skills.
- Verified: 14 tests, 100% coverage on contract; CI green.
