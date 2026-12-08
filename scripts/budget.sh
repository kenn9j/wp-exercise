#!/usr/bin/env bash
# Check that agent context files stay within their byte budgets.
# Usage: budget.sh   (run from the repo root; no arguments)
# Limits: .ruler/AGENTS.md 8000, .ruler/PROJECT_REFERENCE.md 6000, AGENTS.md 16000.
# Read-only; exits 1 on the first file over budget.
set -euo pipefail

check() {
  local file=$1 limit=$2 label=$3
  [ "$(wc -c < "$file")" -le "$limit" ] || {
    echo "$label over $limit bytes"
    exit 1
  }
}

check .ruler/AGENTS.md 8000 ".ruler/AGENTS.md"
check .ruler/PROJECT_REFERENCE.md 6000 "PROJECT_REFERENCE"
check AGENTS.md 16000 "AGENTS.md"
