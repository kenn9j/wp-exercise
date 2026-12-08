## Fallback review: PR #34 (Lane C: replayer and compaction)

Reviewer: separate reviewer subagent (claude-opus-5-5) that did not see the lane's session. **Verdict: changes requested.**
What the reviewer ran: 73 tests pass, 100% coverage. A property check of 3,000 random turn sets, including ties, late turns and late key facts, each in 5 shuffled orders: incremental and batch are always equal. Only `src/memory/` is touched.

| # | Severity | Finding | Fix |
|---|---|---|---|
| 1 | medium | `compaction.py:14-15,24,69`: turns are sorted and compared by `fmt_ts(event_ts)`, which drops fractional seconds. Rule 4 orders by `event_ts`, and dbt orders by the real TIMESTAMP, so two turns in the same second can be ordered differently in Python and dbt. | Sort by `(event_ts datetime, turn_id)`; format only on output. |
| 2 | low | `compaction.py:48`: on a duplicate turn_id with a different payload, batch keeps the last copy while incremental keeps the first (rule 2: the first one wins). | Keep the first copy (`setdefault`). |
| 3 | low | Applying a turn again after it rolled into the summary counts it twice unless `seen` is passed. | Document that idempotency relies on upstream dedup (rule 2), or require `seen`. |
| 4 | low | `test_apply_twice_is_idempotent` always passes `seen`; there is no test with tied or fractional `event_ts`. | Add a tie case and a fractional-second case; rename or add an idempotency test without `seen`. |
| 5 | nit | `apply_turn(None, t, seen={t.turn_id})` returns a memory containing t. | Return the memory unchanged. |
| 6 | nit | The replayer drops whitespace-only lines, where batch ingest would dead-letter them as `invalid_json`; it also opens files without an explicit encoding. | Pass blank lines through to ingest; open with `encoding="utf-8"`. |

### Responses (WP-Builder, 11:27)
All fixes are new commits from the Lane C session: 0a51266 added the review findings as tests first, 61f3c38 is the fix, cb3e9c0 is the docstring (blank lines). No history was rewritten.
| # | Response |
|---|---|
| 1 | Fixed: turns are ordered and key facts compared by the real `event_ts` datetime, then `turn_id`; timestamps are formatted only on output. Tie and fractional-second tests added (batch and incremental). |
| 2 | Fixed: batch keeps the first copy of a duplicate turn_id, the same as incremental (rule 2). |
| 3 | Documented: `apply_turn` is idempotent for turns already folded into the summary when `seen` is passed or upstream dedup holds (rule 2). |
| 4 | Fixed: the test is renamed for what it checks (`seen`); an idempotency test without `seen` is added. |
| 5 | Fixed: `apply_turn(None, t, seen={t.turn_id})` returns None. |
| 6 | Per WP-Builder's ruling: the replayer yields raw lines, blank ones included, and ingest ignores them; files are opened as UTF-8. |
Verified: 80 tests (Lane C session); CI green on cb3e9c0. With main merged in, the full suite is 170 passed. Integration check by WP-Builder: replay turn by turn equals the dbt batch for all 10 customers (0 differences), and also with arrival order shuffled.
