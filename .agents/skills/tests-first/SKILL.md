---
name: tests-first
description: Write and commit tests from the contract before any implementation in a lane.
---
1. Read `src/contract/README.md` and `src/contract/fixtures/expected.json`.
2. Write tests in your own directory that assert the contract's expected results on the fixtures.
3. Run them; they must fail for the right reason. Commit: `test(<lane>): tests from contract`.
4. Implement until green. Commit separately. Keep coverage at 65% or more.
