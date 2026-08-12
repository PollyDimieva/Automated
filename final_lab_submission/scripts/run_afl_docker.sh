#!/usr/bin/env bash
# Host script: run AFL experiments inside the course Dev Container image.

set -euo pipefail
source "$(dirname "$0")/config.env.sh"

IMAGE="${AISTR_IMAGE:-clintoncao/aistr:latest}"
JI="${JAVA_INSTRUMENTATION_ROOT}"

if [[ ! -d "$JI" ]]; then
  echo "Set JAVA_INSTRUMENTATION_ROOT in scripts/config.env.sh" >&2
  exit 1
fi

echo "Starting AFL in Docker ($IMAGE)..."
echo "Results -> $RESULTS_ROOT/afl"

docker run --rm --platform linux/amd64 --entrypoint "" \
  -v "$FINAL_LAB_ROOT:$FINAL_LAB_ROOT" \
  -v "$JI:/home/str/JavaInstrumentation" \
  -v "$FINAL_LAB_ROOT/results/afl:/results/afl" \
  -v "$FINAL_LAB_ROOT/scripts/analyze_afl.py:/scripts/analyze_afl.py:ro" \
  -v "$FINAL_LAB_ROOT/scripts/afl/run_afl_suite.sh:/scripts/run_afl_suite.sh:ro" \
  -e OUT_ROOT=/results/afl \
  -e RERS_C_DIR="${RERS_C_DIR:-/home/str/RERS}" \
  -e AFL_PATH="${AFL_PATH:-/home/str/AFL/afl-2.52b}" \
  "$IMAGE" \
  /bin/bash /scripts/run_afl_suite.sh

echo "Done."
