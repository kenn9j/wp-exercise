# Review: PR #44 (Integration, #21)

## WP-Builder fallback review (12:01)
Reviewer: separate reviewer subagent (claude-sonnet-5-5) that did not write the runner. **Verdict: approve, 2 SHOULD.** It confirmed the convergence test is not vacuous: real seed-42 data, a real `dbt build`, a per-customer field diff, and a guard against empty results. It reproduced 177 tests, the demo counts and `0 differences`. The shuffled-order exclusion covers only C002 (reused turn_id). No secrets or private names.
| # | Sev | Finding | Response |
|---|---|---|---|
| 1 | should | `main` silently deletes whatever `--db` points at (e.g. `WP_DB` set to a real file); `.wal` is left behind. | Fixed in 1e86456 (test 5102ca4): refuses outside `data/` without `--force`, removes the `.wal`, prints what it replaces. |
| 2 | should | The module-level `skipif(dbt missing)` could silently skip every convergence test. | Fixed: in CI a missing dbt raises an error, so nothing is skipped; locally a per-test marker. |
| 3 | could | A traceback when `dbt` is not on PATH. | Fixed: clean message, exit 2. |
| 4 | could | A crash printing the sample when `user_memory` is empty. | Fixed: guarded. |
| 5 | could | "WARN=3 are the fixture-equality tests" was not traced by the reviewer. | Accepted as stated by Lane B's design in #36 (expected.json tests only warn in real mode); not re-traced. |
Verified after the fixes: 178 passed, 96.5% coverage; `CI=1 pytest src/pipeline` 5 passed with none skipped; `just demo` convergence 10 customers, 0 differences.
