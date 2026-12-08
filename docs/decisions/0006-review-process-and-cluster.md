# 0006 Review process for this repo, and the kind cluster is pre-existing

Status: decided (Kenny, 11:27 and 11:50; KIND at 11:12)
Date: 2026-12-08. Decided by: Kenny

Context: external reviews arrived late or after merge, which held up the merge chain; the KIND work needed a cluster, and this machine's default kube context is a production cluster.
Decision:
1. A green PR is labelled `to:reviewer`. If no review arrives within 10 minutes, WP-Builder runs an independent reviewer subagent that has not seen the author's work, and says so on the PR.
2. Every re-review after fixes is also run by WP-Builder's reviewers; the PR keeps `to:reviewer` so a late external review can still land.
3. Late findings on merged PRs are fixed forward in a new PR (as with #43); findings and responses go to `docs/reviews/`.
4. KIND reuses an existing kind cluster (default `linx`); recipes never create or delete clusters, touch only the `wp-memory` namespace, and derive the kube context as `kind-<cluster>`, never from the environment.
Rejected: holding merges until every external review arrives (it would have pushed integration past the time box); creating a throwaway cluster per run (slower; the existing cluster already had observability).
Consequence: every PR carries a review record in `docs/reviews/`; `justfile` and `scripts/kind-*.sh` enforce point 4.
