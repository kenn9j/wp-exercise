# 0002 Two builds of memory must converge; rules pinned in the contract

Status: decided (Kenny, 10:20)

Decision: `user_memory` is built twice: by dbt in batch and by Python compaction turn by turn. A convergence test asserts both give the same state. Ordering, intent rules, recent-turn window, summary shape, duplicate handling and timestamp format are fixed in `src/contract/README.md`, with hand-checked expected outputs in `src/contract/fixtures/expected.json` that every lane tests against.
Why: catches lane disagreement in each lane's own CI instead of at integration.
