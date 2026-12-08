#!/usr/bin/env bash
# Apply the k8s manifests to the kind cluster and restart the replayer.
# Usage: kind-up.sh <cluster>   (image build and load happen in the justfile recipe first)
# Safety: every kubectl call is pinned with --context kind-<cluster>, derived here,
# never taken from the environment. Run kind-guard.sh before this script.
set -euo pipefail

cluster="${1:?usage: kind-up.sh <cluster>}"
context="kind-${cluster}"

kubectl --context "$context" apply -f k8s/00-namespace.yaml
kubectl --context "$context" apply -f k8s/
kubectl --context "$context" -n wp-memory rollout restart deployment/replayer
