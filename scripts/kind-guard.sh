#!/usr/bin/env bash
# Refuse to continue unless the kind cluster and its kube context exist.
# Usage: kind-guard.sh <cluster>   (the justfile passes KIND_CLUSTER, default "linx")
# Safety: the context is derived as kind-<cluster>; it is never read from the environment.
# Read-only: lists clusters and contexts, creates nothing.
set -euo pipefail

cluster="${1:?usage: kind-guard.sh <cluster>}"
context="kind-${cluster}"

kind get clusters 2>/dev/null | grep -qx "$cluster" || {
  echo "kind cluster '$cluster' not found: create it first (these recipes never create clusters)"
  exit 1
}
kubectl config get-contexts -o name | grep -qx "$context" || {
  echo "context $context missing"
  exit 1
}
