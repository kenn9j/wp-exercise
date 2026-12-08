## Fallback review: PR #33 (Lane A: ingest)

Reviewer: separate reviewer subagent (claude-opus-5-5) that did not see the lane's session. **Verdict: changes requested.**
What the reviewer ran: 41 tests pass, 99% coverage. Matches `expected.json` on the fixtures (8 landed, 1 `schema_invalid`, 1 duplicate skipped; a re-run changes nothing). Only `src/ingest/` is touched. Every finding below was reproduced against `redact()` or `load()`.

| # | Severity | Finding | Fix |
|---|---|---|---|
| 1 | high | `redact.py:18`: the account pattern accepts `-` and spaces, so dates and amounts become `[ACCOUNT]` and are lost for good, e.g. `due 2026-07-01` → `due [ACCOUNT]`, `$10000000` → `$[ACCOUNT]`, `12345678.90` → `[ACCOUNT].90`. | Exclude dates, `$` and decimals; add negative tests. |
| 2 | high | Card numbers as one run of digits (13–19) are not redacted: `Card 4111111111111111` passes unchanged; the spaced form is only partly redacted. | Cover 8–19 digits. |
| 3 | medium | Common addresses pass in clear: lowercase `12 smith st`, `12 McDonald Street`, `7 O'Connor Road`, `Way/Terrace/Close` street types, suburb/state/postcode. False positive: `2 Years Drive`. | Wider street types, case-insensitive, names with apostrophes and hyphens; tests both ways. |
| 4 | medium | `sources.py:13`: one non-UTF-8 byte raises out of `load()` and stops the batch. | Decode per line; dead-letter undecodable lines as `invalid_json`. |
| 5 | low | `ingest_line("")` dead-letters while `load` skips blank lines, so per-line and per-file ingest differ. | Blank or whitespace-only lines are ignored inside `ingest_line` (WP-Builder ruling, also applies to the replayer). |
| 6 | low | Deeply nested JSON raises `RecursionError` instead of being dead-lettered. | Catch it → `invalid_json`. |
| 7 | low | A UTF-8 BOM dead-letters a valid first line. | Open with `utf-8-sig`. |
| 8 | nit | 8-digit landlines and 1300 numbers are tokenised as `[ACCOUNT]` rather than `[PHONE]`. | Deferred: still redacted, so no data leaks; the token label only matters for analytics. |

### Responses (WP-Builder, 11:17)
All fixes are new commits from the Lane A session: 8de8d86 added the review findings as failing tests, 7ea9da7 is the fix. No history was rewritten.
| # | Response |
|---|---|
| 1 | Fixed: dates (`2026-07-01`, `01 07 2026`, ISO with time), `$` amounts and decimals are left unchanged; negative tests added. |
| 2 | Fixed: 8–19 digit runs, the spaced card form and `BSB 000-000 account 00000000` become `[ACCOUNT]`, never `[PHONE]`. |
| 3 | Fixed: case-insensitive, wider street types, apostrophe and hyphen names, trailing suburb/state/postcode. Known limit: a short phrase such as "1 more way" can still read as an address (a false positive is preferred over a leak). |
| 4 | Fixed: a line that is not valid UTF-8 is dead-lettered as `invalid_json`, and the batch continues. |
| 5 | Fixed under WP-Builder's ruling: blank or whitespace-only lines return `ignored` from `ingest_line`, so the batch and per-line paths agree. |
| 6 | Fixed: `RecursionError` → `invalid_json`. |
| 7 | Fixed: the BOM is stripped (`utf-8-sig`). |
| 8 | Deferred (nit): the numbers are still redacted, only the token label differs. |
Verified: 76 tests, 99% coverage (Lane A session); CI green on 7ea9da7. Integration check by WP-Builder on all four branches merged: no email, phone or long digit runs remain in `raw_turns` from seed-42 data.

## Grace review (delta check at 9700432, 11:21)
Reviewer: Grace (agent), measured on her own run; her full review is pinned at `a3f8f46`. **1 MUST, 0 SHOULD, 0 COULD.** She confirmed her earlier MUST (account numbers), the blank-line finding and the address and date findings are resolved.
| # | Finding | Response |
|---|---|---|
| MUST 1 | The narrowed account rules left international phone numbers in clear (`+1 415 555 0132`, `+44 20 7946 0958`, `0011 61 412 345 678`), a regression from `a3f8f46`, where they were masked. | Fixed by WP-Builder: tests first (Grace's inputs plus her "unchanged" cases), then her three phone alternatives; 104 tests pass. |
| not blocking | `PO Box 1234 Sydney` is unredacted; an IBAN keeps its last two digits. | Raised as a `deferred` issue, as Grace suggested. |
