# wp-exercise: conversation memory for a home-loan assistant

## Purpose
A home-loan customer talks to the bank over months, across channels and staff. An assistant helping them
needs the last few things they said and the few facts from their history that still matter. This slice
keeps a per-customer memory current, compact and auditable: batch history and a simulated live queue
share one validated, redacted path; older turns are compacted, recent turns kept verbatim; replaying
turn by turn reaches the same state as loading in batch; quality is monitored against thresholds.
All data is synthetic.

## Run it
```
just setup
just test
just demo
```

## Pre-clock work
About 30 minutes of framing with Claude before 10:00: problem statement, architecture, issue plan and the
orchestrator prompt. No solution code was written before the clock.

## Agents used
| Agent | Model | Did |
|---|---|---|
| WP-Builder (orchestrator, integrator) | claude-opus-5-5 | Issues and board, scaffold, contract, integration |
| _lanes filled in as they run; see `.agents/lanes.md`_ | | |

## Planted defects (test cases)
Filled in by the data generator (#8).

## Traceability
| Requirement | Issue | PR | Test |
|---|---|---|---|
| One validated, redacted path for batch and live | #12 #18 | | |
| Compaction keeps last 3 verbatim | #18 | | |
| Replay converges with batch | #21 | | |
| Monitors: timeliness, volume, validity, uniqueness | #24 #15 | | |
| Container and KIND manifests | #25 | | |
