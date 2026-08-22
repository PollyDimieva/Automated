#!/usr/bin/env bash
# Run all Java fuzzer experiments (hill, random, restarts).

set -euo pipefail
source "$(dirname "$0")/config.env.sh"
RUN="$FINAL_LAB_ROOT/scripts/run_fuzzer_experiments.sh"

mkdir -p "$LAB_HILL" "$LAB_RANDOM" "$LAB_RESTARTS"

sync_code() {
  cp "$FINAL_LAB_ROOT/code/hill_climber/FuzzingLab.java" "$LAB_HILL/FuzzingLab.java"
  cp "$FINAL_LAB_ROOT/code/random_fuzzer/FuzzingLab.java" "$LAB_RANDOM/FuzzingLab.java"
  cp "$FINAL_LAB_ROOT/code/hill_restarts/FuzzingLab.java" "$LAB_RESTARTS/FuzzingLab.java"
}

echo "=========================================="
echo "Final Lab experiments — $(date)"
echo "=========================================="

sync_code

echo ""
echo ">>> [1/3] Hill climber (Task 1 + Task 3 base)"
"$RUN" Lab1 task2

echo ""
echo ">>> [2/3] Random fuzzer (Task 1)"
"$RUN" Lab1_Random random

echo ""
echo ">>> [3/3] Hill climber + random restarts (Task 3 improved)"
"$RUN" Lab1_RandomRestarts restarts

echo ""
echo "Java runs complete."
