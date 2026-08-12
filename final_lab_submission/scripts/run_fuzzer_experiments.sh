#!/usr/bin/env bash
# Usage: run_fuzzer_experiments.sh <lab_dir> <log_prefix>

set -euo pipefail

LAB_DIR="${1:?lab directory required (e.g. Lab1)}"
LOG_PREFIX="${2:?log prefix required (e.g. task2)}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/$LAB_DIR"

PROBLEMS_DIR="../instrumented_fuzzing"
JAR="../target/aistr.jar"
ERRORS="../Errors.java"
PROBLEMS=(11 12 13 14 15 17)
NUM_RUNS=5
JAVA_OPTS=(-Xmx8g)

if [[ ! -f "$JAR" ]]; then
  echo "Missing $JAR" >&2
  exit 1
fi

compile_fuzzer() {
  local problem="$1"
  rm -f FuzzingLab.java FuzzingLab.class FuzzingLab\$1.class 2>/dev/null || true
  mkdir -p nl/tudelft/instrumentation/fuzzing

  if [[ -f FuzzingLab.java ]]; then
    cp FuzzingLab.java nl/tudelft/instrumentation/fuzzing/FuzzingLab.java
    rm -f FuzzingLab.java
  elif [[ -f nl/tudelft/instrumentation/fuzzing/FuzzingLab.java ]]; then
    cp nl/tudelft/instrumentation/fuzzing/FuzzingLab.java FuzzingLab.java
    cp FuzzingLab.java nl/tudelft/instrumentation/fuzzing/FuzzingLab.java
    rm -f FuzzingLab.java
  else
    echo "No FuzzingLab.java found in $LAB_DIR" >&2
    exit 1
  fi

  javac -cp ".:$JAR" -d . "$ERRORS" "$PROBLEMS_DIR/Problem${problem}.java" \
    nl/tudelft/instrumentation/fuzzing/FuzzingLab.java
  cp nl/tudelft/instrumentation/fuzzing/FuzzingLab.java FuzzingLab.java
}

print_summary() {
  local log="$1"
  python3 - <<'PY' "$log"
import sys, re
from pathlib import Path
p = Path(sys.argv[1])
raw = p.read_bytes()
text = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8', errors='replace')
idx = text.find('=== SUMMARY')
if idx >= 0:
    print(text[idx:idx+600])
for line in text.splitlines():
    if '[NEW ERROR]' in line:
        print(line)
PY
}

log_is_complete() {
  local p="$1" run="$2" prefix="$3"
  local candidates=("problem${p}_${prefix}_run${run}_log.txt")
  if [[ "$prefix" == "task2" ]]; then
    candidates+=("problem${p}_run${run}_log.txt")
  fi
  for log in "${candidates[@]}"; do
    if [[ -f "$log" ]] && python3 - "$log" <<'PY' 2>/dev/null
import re, sys
from pathlib import Path
raw = Path(sys.argv[1]).read_bytes()
text = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8', errors='replace')
if 'hs_err_pid' in text and 'Unique branches visited globally' not in text:
    sys.exit(1)
if re.search(r'Unique branches visited globally:\s*\d+.*?Unique errors found:\s*\d+', text, re.S):
    sys.exit(0)
if '=== SUMMARY' in text:
    sys.exit(0)
sys.exit(1)
PY
    then
      return 0
    fi
  done
  return 1
}

for p in "${PROBLEMS[@]}"; do
  echo ""
  echo "=============================================="
  echo "Running $LAB_DIR on Problem $p"
  echo "=============================================="

  compile_fuzzer "$p"

  for run in $(seq 1 "$NUM_RUNS"); do
    if [[ "$LOG_PREFIX" == "task2" ]]; then
      log="problem${p}_run${run}_log.txt"
    else
      log="problem${p}_${LOG_PREFIX}_run${run}_log.txt"
    fi
    if log_is_complete "$p" "$run" "$LOG_PREFIX"; then
      echo "Skipping Problem $p run $run (already complete)"
      continue
    fi
    echo ""
    echo "--- Problem $p | Run $run of $NUM_RUNS (5 mins) -> $log ---"

    java "${JAVA_OPTS[@]}" -cp ".:$JAR" "Problem${p}" > "$log"

    echo "Run $run finished."
    print_summary "$log"
  done
done

echo ""
echo "All experiments completed in $LAB_DIR (prefix: $LOG_PREFIX)"
