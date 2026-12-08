#!/usr/bin/env bash
# Save the podman image to a tar and load it into the existing kind cluster.
# Usage: kind-load.sh <cluster> <image-ref>
# Needs KIND_EXPERIMENTAL_PROVIDER=podman (exported by the justfile).
# Safety: only `kind load ... --name <cluster>`; the temp tar is removed on exit.
set -euo pipefail

cluster="${1:?usage: kind-load.sh <cluster> <image-ref>}"
image="${2:?usage: kind-load.sh <cluster> <image-ref>}"
tar=$(mktemp -t wp-memory-dev.XXXXXX)

trap 'rm -f "$tar"' EXIT
podman save -o "$tar" "$image"
kind load image-archive "$tar" --name "$cluster"
