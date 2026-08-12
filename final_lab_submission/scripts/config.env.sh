# Source from other scripts:  source "$(dirname "$0")/config.env.sh"

FINAL_LAB_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Full JavaInstrumentation checkout (Z3, maven build, instrumentation Main, RERS sources)
if [[ -z "${JAVA_INSTRUMENTATION_ROOT:-}" ]]; then
  for candidate in \
    "$HOME/JavaInstrumentation" \
    "/mnt/c/Users/pdimi/JavaInstrumentation" \
    "/mnt/c/Users/pdimieva/JavaInstrumentation" \
    "/mnt/c/Users/${USER}/JavaInstrumentation" \
    "/mnt/c/Users/${USERNAME}/JavaInstrumentation" \
    "/c/Users/pdimi/JavaInstrumentation" \
    "/c/Users/pdimieva/JavaInstrumentation" \
    "/c/Users/${USER}/JavaInstrumentation" \
    "/c/Users/${USERNAME}/JavaInstrumentation" \
    "C:/Users/pdimi/JavaInstrumentation" \
    "C:/Users/pdimieva/JavaInstrumentation" \
    "C:/Users/${USER}/JavaInstrumentation" \
    "C:/Users/${USERNAME}/JavaInstrumentation"; do
    if [[ -d "$candidate" ]]; then
      JAVA_INSTRUMENTATION_ROOT="$candidate"
      break
    fi
  done
fi
JAVA_INSTRUMENTATION_ROOT="${JAVA_INSTRUMENTATION_ROOT:-$HOME/JavaInstrumentation}"

PROBLEMS=(11 12 13 14 15 17)
NUM_RUNS=5
TIME_LIMIT_SEC=300
TIME_LIMIT_MS=$((TIME_LIMIT_SEC * 1000))

JAR="$FINAL_LAB_ROOT/target/aistr.jar"
INSTRUMENTED_FUZZING="$FINAL_LAB_ROOT/instrumented_fuzzing"
ERRORS="$FINAL_LAB_ROOT/Errors.java"

# Lab run directories (logs written here)
LAB_HILL="$FINAL_LAB_ROOT/Lab1"
LAB_RANDOM="$FINAL_LAB_ROOT/Lab1_Random"
LAB_RESTARTS="$FINAL_LAB_ROOT/Lab1_RandomRestarts"

# Parsed outputs
RESULTS_ROOT="$FINAL_LAB_ROOT/results"
