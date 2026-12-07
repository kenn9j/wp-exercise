# AI engineering and implementation prerequisites

## How the work is built
| Role | Who | Does | Model |
|---|---|---|---|
| Decider | Kenny | Approves design, rules on blockers, merges every PR | human |
| Orchestrator and integrator | WP-Builder (one Claude Code session) | Board, scaffold, contract, integration, status at checkpoints | claude-opus-5-5 |
| Lanes A, B, C | One delegated Claude Code session each, in its own git worktree | One issue, one directory, tests first | claude-sonnet-5-5 |
| Tasks (data generator, monitors, container) | Subagents | Small, well-specified pieces | claude-haiku-5-5 |
| Reviewer | Grace, or a reviewer subagent that has not seen the lane | Reviews green PRs | claude-opus-5-5 (fallback) |

The authoritative mapping is `.agents/lanes.md`.

**Why it holds together.**
- **One contract before any lane.** Schema, rules, fixtures and expected outputs merge in PR 1. Each lane only gets the contract, its issue and its directory.
- **Tests first.** Each lane commits tests written from the contract before its implementation. Kenny reads the tests, not all the code.
- **Ownership by directory.** No two lanes touch the same file. Shared files (`pyproject.toml`, `justfile`, CI, version) belong to the orchestrator.
- **Evidence in the repository.** The board's status is the commitment. PR labels record the hand-offs (`to:reviewer`, `to:builder`). Review findings and their fixes go in `docs/reviews/`; decisions go in `docs/decisions/`.
- **The human gate.** Agents never merge, force-push or close issues. Kenny merges.

## Prerequisites to run it
| Need | Version | Why |
|---|---|---|
| Python | 3.11+ | Pipeline, tests |
| uv | 0.7+ | Installs everything else, including dbt-duckdb and DuckDB (`just setup`) |
| just | any | Command runner (`just test`, `just demo`) |
| git, gh | any | Clone, PRs |
| Docker or Podman, kind, kubectl | recent | Only for the container and KIND stretch (`just kind-up`) |

No secrets, cloud accounts or network services are needed. All data is synthetic and generated from a seed.

## Coding references
These live in `docs/reference/`: general guidelines, plus Python, SQL and Bash.
