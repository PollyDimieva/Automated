#!/usr/bin/env bash
# Run inside Dev Container (clintoncao/aistr:latest).
# AFL on RERS Reachability C problems 11-15, 17 — 5 min × 5 runs each.

set -euo pipefail

PROBLEMS=(11 12 13 14 15 17)
NUM_RUNS="${NUM_RUNS:-5}"
TIME_LIMIT_SEC="${TIME_LIMIT_SEC:-300}"
AFL_PATH="${AFL_PATH:-/home/str/AFL/afl-2.52b}"
RERS_C_DIR="${RERS_C_DIR:-/home/str/RERS}"
OUT_ROOT="${OUT_ROOT:-/results/afl}"

mkdir -p "$OUT_ROOT"

seed_upper_for_problem() {
  local pid="$1"
  case "$pid" in
    17) echo 20 ;;
    *)  echo 10 ;;
  esac
}

rers_c_source() {
  local pid="$1"
  local candidates=(
    "$RERS_C_DIR/Problem${pid}.c"
    "$RERS_C_DIR/problem${pid}.c"
    "$RERS_C_DIR/Problem${pid}/Problem${pid}.c"
    "$RERS_C_DIR/problem${pid}/problem${pid}.c"
    "/home/str/RERS/ReachabilityC/Problem${pid}.c"
    "/home/str/RERS/Problem${pid}/Problem${pid}.c"
    "/home/str/RERS/problem${pid}/problem${pid}.c"
    "/home/str/RERS/Problem${pid}.c"
    "/home/str/RERS/problem${pid}.c"
  )

  for candidate in "${candidates[@]}"; do
    if [[ -f "$candidate" ]]; then
      echo "$candidate"
      return 0
    fi
  done

  printf 'Missing Problem%s.c (searched: %s)\n' "$pid" "${candidates[*]}" >&2
  return 1
}

patch_problem() {
  local src="$1"
  local dst="$2"
  python3 - <<'PY' "$src" "$dst"
import sys, re
src, dst = sys.argv[1], sys.argv[2]
text = open(src).read()
text = re.sub(
    r'extern\s+void\s+__VERIFIER_error\s*\(\s*int\s*\)\s*;',
    '''void __VERIFIER_error(int i) {
  fprintf(stderr, "error_%d ", i);
  assert(0);
}''',
    text,
    count=1,
)
text = re.sub(
    r'(\s*)scanf\s*\(\s*"%d"\s*,\s*&input\s*\)\s*;',
    r'\1if (scanf("%d", &input) != 1) return 0;',
    text,
)
open(dst, 'w').write(text)
PY
}

compile_afl() {
  local src="$1"
  local bin="$2"
  "$AFL_PATH/afl-gcc" "$src" -o "$bin" -w
}

run_afl_once() {
  local pid="$1"
  local run="$2"
  local work="$OUT_ROOT/problem${pid}/run${run}"
  local tests="$work/tests"
  local findings="$work/findings"
  local src="$work/Problem${pid}.c"
  local bin="$work/Problem${pid}"
  local compile_log="$work/compile.log"
  local probe_log="$work/probe.log"
  local afl_log="$work/afl.log"

  mkdir -p "$tests" "$findings"
  rm -rf "$findings"/*
  rm -f "$bin" "$compile_log" "$probe_log" "$afl_log"

  local seed_max
  seed_max="$(seed_upper_for_problem "$pid")"
  for i in $(seq 1 "$seed_max"); do
    printf '%s\n' "$i" > "$tests/seed_${i}.txt"
  done
  printf '4\n3\n%s\n' "$seed_max" > "$tests/seed_trace.txt"

  local source_path
  if ! source_path="$(rers_c_source "$pid")"; then
    echo "Problem $pid source not found. AFL was not started." > "$work/analyze_summary.txt"
    return 0
  fi

  patch_problem "$source_path" "$src"

  if ! compile_afl "$src" "$bin" > "$compile_log" 2>&1; then
    echo "Problem $pid compilation failed. AFL was not started." > "$work/analyze_summary.txt"
    tail -50 "$compile_log" >> "$work/analyze_summary.txt" 2>/dev/null || true
    return 0
  fi

  echo "=== AFL Problem $pid run $run (${TIME_LIMIT_SEC}s) ==="
  export AFL_SKIP_CPUFREQ=1
  export AFL_I_DONT_CARE_ABOUT_MISSING_CRASHES=1
  export AFL_NO_AFFINITY=1

  # Quick startup probe: verify the compiled binary can at least execute a seed.
  timeout 10s "$bin" < "$tests/seed_1.txt" > "$probe_log" 2>&1 || true

  timeout "${TIME_LIMIT_SEC}s" \
    "$AFL_PATH/afl-fuzz" -m none -t 2000 -d -i "$tests" -o "$findings" -- "$bin" \
    > "$afl_log" 2>&1 || true

  if [[ -f "$findings/fuzzer_stats" ]]; then
    python3 /scripts/analyze_afl.py "$findings" "$bin" > "$work/analyze_summary.txt" 2>&1 || true
  else
    echo "No fuzzer_stats — AFL may have failed to start" > "$work/analyze_summary.txt"
    echo "--- afl.log ---" >> "$work/analyze_summary.txt"
    tail -50 "$afl_log" >> "$work/analyze_summary.txt" 2>/dev/null || true
    echo "--- probe.log ---" >> "$work/analyze_summary.txt"
    tail -50 "$probe_log" >> "$work/analyze_summary.txt" 2>/dev/null || true
  fi
}

for pid in "${PROBLEMS[@]}"; do
  for run in $(seq 1 "$NUM_RUNS"); do
    summary="$OUT_ROOT/problem${pid}/run${run}/analyze_summary.txt"
    stats="$OUT_ROOT/problem${pid}/run${run}/findings/fuzzer_stats"
    if [[ -f "$stats" ]] && [[ -f "$summary" ]] && grep -qE "Found [0-9]+ unique errors" "$summary" 2>/dev/null; then
      echo "Skipping problem $pid run $run (complete)"
      continue
    fi
    run_afl_once "$pid" "$run"
  done
done

echo "AFL suite done. Results in $OUT_ROOT"
