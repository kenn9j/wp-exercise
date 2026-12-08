## Fallback review: PR #39 (Monitors as metrics)

Reviewer: separate reviewer subagent (claude-opus-5-5) that did not see the monitors subagent's work. **Verdict: changes requested.** It ran on the branch merged with main (122 tests pass) against seed-42 data, using `--once` and `--serve`. Each scrape uses a fresh registry, so there are no stale series. Threshold edges are correct. Only `src/monitors/` is touched.

| # | Sev | Finding | Asked fix |
|---|---|---|---|
| 1 | medium | `cli.py:35`: `send_error(500, <exception text>)` puts a multi-line DuckDB message in the HTTP status line, so the response is malformed and leaks the DB path and PID. | A fixed reason; details in `explain` (first line) and stderr. |
| 2 | medium | Any evaluation failure (missing file, fresh DB without tables, write lock held by ingest) gives a 500 or a traceback; the target goes down and alerts resolve; `--once` exits 1 for errors as well as breaches. | Catch `duckdb.Error`: `wp_monitor_up 0` and `wp_monitor_error{kind}` with 200; `--once` exits 2 on error; missing tables count as skipped. Tests for each. |
| 3 | medium | Timeliness measures data age on historical synthetic data (p95 about 335 days), so it breaches permanently. | Say so in the docstring and PR; add freshness `now - max(landed_ts)` as a separate gauge; document the `WP_MON_LAG_P95_S` override for demos. |
| 4 | low | Volume counts every row ever ingested, so the band acts as a ratchet. | Count rows landed in a window (env, default 24 h); name the metric to match. |
| 5 | low | Threshold parsing accepts NaN, rejects `200.0`, and is validated per scrape. | Reject values that are not finite or are negative; accept integral floats; parse once at startup. |
| 6 | low | `--serve` is untested (`cli.py` 54% covered). | A threaded serve test: two scrapes with a row between them, a 404, and the error path. |
| 7 | nit | The branch is behind main. | Merge main. |

## WP-Builder re-review of #39 at `5297b87`
Reviewer: separate re-reviewer subagent (claude-sonnet-5-5), new to this PR; it checked prior findings (fallback and Grace) and the delta. **Verdict: changes requested.**
Tests it ran: Clean worktree at 5297b87, uv sync, then PYTHONPATH=src uv run pytest -q: 148 passed, 98.30% coverage (gate 65%). Ad-hoc scrape() runs on a missing file, an empty DB, a partial raw_turns, an empty raw_turns with the full schema, and a non-main-schema table; Thresholds validation. Secret scan of src/

| Prior finding status | Finding |
|---|---|
| closed | #1 medium: send_error(500) put the multi-line DuckDB message in the status line |
| closed | #2 medium: evaluation failures gave a 500 or a traceback, and --once exited 1 for errors |
| closed | #3 medium: timeliness breaches permanently on historical data, with no freshness gauge or docs |
| closed | #4 low: volume counted every row ever ingested |
| closed | #5 low: threshold parsing accepted NaN, rejected 200.0, and ran per scrape |
| closed | #6 low: --serve was untested |
| closed | #7 nit: branch behind main |
| open | Grace's review |

| New | Finding |
|---|---|
| should | Skipped monitors still export 0.0. prometheus_client exports an unlabelled Gauge as 0.0 even when it was never set. The module docstring says skipped monitors p |
| could | information_schema.tables is filtered by table_name only, with no schema filter. |
| could | On the seeded or historical fixture data, volume_landed_below_min and freshness_s breach permanently, in addition to the timeliness breach that is documented. |

**WP-Builder response:** SHOULD (skipped monitors export 0.0) sent to the monitors subagent; COULDs: schema filter included if cheap, threshold defaults documented as demo-breaching.
`to:reviewer` stays on for a late review from Grace.
### Fix after re-review
Skipped monitors publish no unlabelled value: tests first (06a0155, 4e5dfc3), then the fix (96b390b); table lookup filtered to schema `main`. 150 tests; CI green.
