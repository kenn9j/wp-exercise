## Fallback review: PR #36 (Lane B: dbt models)

Reviewer: separate reviewer subagent (claude-opus-5-5) that did not see the lane's session. **Verdict: changes requested.**
What the reviewer ran: `dbt build` on an empty DuckDB gives PASS=31. Against an independent Python reference (5 customers, ~125 random turns, many equal and sub-second `event_ts`), user_memory and fct_conversation match exactly. Incremental fct_conversation equals `--full-refresh`. JSON key order and int types are correct. Only `dbt/` is touched.

| # | Severity | Finding | Fix |
|---|---|---|---|
| 1 | high | `macros/raw_turns.sql`, `dbt_project.yml`: default `raw_turns_source: auto` quietly reads the fixture seed when `main.raw_turns` is missing (wrong `WP_DB`, ingest not run), and all 31 checks stay green. | Default `real`, which fails loudly; CI opts into fixtures with `--vars '{raw_turns_source: fixtures}'` (WP-Builder changes CI). |
| 2 | high | `fct_conversation` (delete+insert) never removes rows, so after a switch from fixtures to real, fixture conversations V001–V003 remain and the build still passes. | Build as a table (or delete orphans); add a `relationships` test to `fct_turn`. |
| 3 | medium | `fct_turn.sql:13`: `\b` in RE2 is ASCII-only, unlike Python `re`, so `éhardship`, `balanceé`, `complaintß` and others get different intents. | Use `(?:^|[^\p{L}\p{N}_])kw(?:$|[^\p{L}\p{N}_])`. |
| 4 | medium | `assert_fct_turn_equals_python_classify` re-derives the intent with the same DuckDB regex, so it cannot catch a difference from Python. | Commit an edge-case CSV of (text, Python intent) and assert against it. |
| 5 | low | Keywords are not regex-escaped (Python uses `re.escape`). | Escape the metacharacters. |
| 6 | low | The user_memory test casts both sides to typed structs, which hides type drift (string vs int). | Compare the parsed JSON values themselves. |

Cross-lane note: Lane C's ordering by formatted timestamps (dropping sub-seconds) is already being fixed in #34.

### Responses (WP-Builder, 11:06)
All fixes are new commits: fe06b89 added the tests first, 6ea0a6c is the fix (Lane B session); 38c9f92 and 674f3b6 are the CI changes (WP-Builder). No history was rewritten.
| # | Response |
|---|---|
| 1 | Fixed: the default is `real` and `auto` is removed. A plain build on an empty DB fails at compile time and names the missing source and the fixtures var. CI opts in with `--vars '{raw_turns_source: fixtures}'`. |
| 2 | Fixed: a post-hook deletes fct_conversation rows not in fct_turn, plus a `relationships` test; a switch from fixtures to real leaves no fixture rows. |
| 3 | Fixed: Unicode-aware boundary via macro `keyword_match`. Known gap: `İ` (U+0130) lowercases differently in Python and DuckDB; obscure, documented, not fixed (synthetic data is ASCII). |
| 4 | Fixed: `seeds/intent_edge_cases.csv` (93 rows, expected values produced by `contract.intent.classify`) with a parity test; the old test is renamed `assert_fct_turn_matches_dbt_rule_reference`. |
| 5 | Fixed: keywords are regex-escaped. |
| 6 | Fixed: the user_memory test compares (path, JSON type, value) leaves; no struct casts. |
Verified: CI green on 674f3b6, with pytest 14 passed and dbt build PASS=34 ERROR=0.
WP-Builder slip: 38c9f92 broke the workflow YAML (`: ` in a plain scalar), so CI did not run on two pushes; fixed in 674f3b6.

## WP-Builder re-review of #36 at `a4a126d`
Reviewer: separate re-reviewer subagent (claude-sonnet-5-5), new to this PR; it checked prior findings (fallback and Grace) and the delta. **Verdict: approve.**
Tests it ran: At a4a126d in a scratch worktree (since removed): uv sync and PYTHONPATH=src uv run pytest gave 14 passed, 100% coverage. dbt build with raw_turns_source fixtures gave PASS=34 WARN=0 ERROR=0. dbt build with the default (real) on a DB without main.raw_turns gave a clear compile error. Real mode with 

| Prior finding status | Finding |
|---|---|
| closed | Fallback 1 / Grace MUST 1: default auto silently read fixtures or asserted nothing; fixture-equality tests PASS with zero rows; empty source |
| closed | Fallback 2: fct_conversation keeps orphan conversations after source switch |
| closed | Fallback 3 / Grace SHOULD 1: ASCII \b vs Python Unicode boundary |
| closed | Fallback 4: Python-equality test was self-referential |
| closed | Fallback 5 / Grace SHOULD 1 (escape half): keywords not regex-escaped |
| closed | Fallback 6: user_memory test cast both sides to typed structs, hiding type drift |
| closed | Grace COULD 1: auto never says which source it resolved |
| closed | Grace COULD 2: incremental model keeps vanished conversations |
| closed | Grace COULD 3: schema.yml hardcodes the eight intents |

| New | Finding |
|---|---|
| could | In real mode nothing asserts that user_memory or fct_conversation match an independent reference; only the consistency guards and non-emptiness run. The expecte |

**WP-Builder response:** Ready. COULD (real-mode equality is only a WARN) deferred: the convergence test in the integration PR (#21) compares dbt `user_memory` with the Python build on real data, field by field.
`to:reviewer` stays on for a late review from Grace.