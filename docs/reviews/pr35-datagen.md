## Fallback review: PR #35 (Synthetic data generator)

Reviewer: separate reviewer subagent (claude-opus-5-5) that did not see the generator's session. **Verdict: changes requested.**
What the reviewer ran: `just gen` and 28 tests pass, 98.9% coverage. The reviewer checked the files themselves: the counts of planted defects are true in the data (malformed lines 61/151/241, duplicates H0007/H0220, out of order H0126/H0181/H0226, late turn R0021, reuse H0110); the output is the same under different hash seeds; all 8 intents appear. Outside `src/datagen/`, only WP-Builder's justfile/.gitignore commit.

| # | Severity | Finding | Fix |
|---|---|---|---|
| 1 | medium | `generate.py:58`: the account number `000-000-0000` has the shape of a phone number, so a redactor will tokenise it `[PHONE]`, not `[ACCOUNT]`. | Bank shape `BSB 000-000 account 00000000`; test pins it. |
| 2 | medium | Quiet-history storyline: the one recent turn (H0300) is an agent line with nothing before it; it carries no customer content or intent. | Make that turn a customer turn. |
| 3 | low | The C001 replay continues V001 on `chat` although its history is `branch`, which adds a second, unplanned channel switch. | Continue on the conversation's own channel. |
| 4 | low | The reused-turn_id row copies `speaker: customer` into an agent slot, giving 3 customer turns in a row. | Override the speaker and text, or reuse an agent turn's id. |
| 5 | low | Replay contains no PII, so redaction on the live path is never exercised. | Put one PII value in a replay customer turn; test it. |
| 6 | low | Tests do not pin the quiet-history storyline or a replay change_of_circumstances turn for a customer with history. | Add both assertions. |
| 7 | nit | The PR body still says the PYTHONPATH issue is unchanged; `export PYTHONPATH := "src"` overrides any existing value. | Update the body; keep the override (the project has no other path). |

### Responses (WP-Builder, 11:03)
All fixes are new commits on the branch: 7d4e9fa added the tests first, a80e122 is the fix. No history was rewritten.
| # | Response |
|---|---|
| 1 | Fixed: the account value is now `BSB 000-000 account 00000000`, pinned by a test. Lane A's redactor is being tested against this shape in #33. |
| 2 | Fixed: H0300 (C005) is a customer turn; a test asserts a gap of more than 90 days and a customer speaker. |
| 3 | Fixed: the C001 replay continues V001 on its history channel (`branch`). |
| 4 | Fixed: the reused id is now an agent turn's (H0111) with agent text, so speakers alternate. |
| 5 | Fixed: PII in replay turn R0017 (C010); tested. |
| 6 | Fixed: tests for the quiet-history and replay change_of_circumstances storylines. |
| 7 | Fixed: PR body updated. The PYTHONPATH override is kept on purpose. |
Verified by the generator subagent: 32 tests pass, 99% coverage; defect counts unchanged (see the PR table). CI green on a80e122.
