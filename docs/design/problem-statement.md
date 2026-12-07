# Problem statement

## Business problem
A home-loan customer talks to the bank over months, across channels and staff. An AI assistant helping
them needs what they said in the last few minutes and the few facts from their history that still matter.
Those arrive from different places at different speeds, so the assistant either forgets the history or
acts on a stale picture of it.

## Why it matters in a regulated bank
- Customer harm: missing a recent change of circumstances leads to wrong guidance.
- Cost: replaying full history into every model call is slow, expensive, and grows with every interaction.
- Compliance: personal data is redacted before storage, and the bank can show what the assistant knew.

## What this slice proves
- Historical and live turns land through the same validated, redacted path.
- Older turns are compacted; recent turns are kept verbatim.
- Replaying turns one by one reaches the same state as loading them in batch.
- Timeliness, volume, validity and uniqueness are monitored against stated thresholds.

## Technical goals
- AI engineering: an orchestrating agent plans and decomposes; three parallel agents build behind a
  contract; a separate agent reviews; a human decides. Evidence is in issues, PRs and decision records.
- Data engineering: one contract, batch and simulated real-time runners, incremental models, an
  accumulating conversation fact, data-quality monitors.
- Path to production: container, Kubernetes manifests, metrics endpoint, and a decision record on what
  changes for a real warehouse and queue.

## Out of scope
The assistant itself, real customer data, production infrastructure. All data is synthetic.
