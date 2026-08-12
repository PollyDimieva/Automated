# Final Lab - Automated Test Generation (RERS Problems 11-15, 17)

## Dependencies

- JDK 8 or newer
- `target/aistr.jar` (included)
- Instrumented problems in `instrumented_fuzzing/` (included)
- Concolic: [JavaInstrumentation](https://github.com/apanichella/JavaInstrumentation) with Z3 (`lib/z3-native/`)
- AFL: Docker Desktop, image `clintoncao/aistr:latest`
- Python 3 with matplotlib (for plots)

Set `JAVA_INSTRUMENTATION_ROOT` in `scripts/config.env.sh` if needed (default: `~/JavaInstrumentation`).

## Timeout and repetitions

- **Time budget:** 300 seconds (5 minutes) per run (`TIME_LIMIT_SEC=300`)
- **Repetitions:** 5 independent runs per technique and problem (`NUM_RUNS=5`)

## Run experiments

### Task 1 and Task 3 (Java fuzzers)

```bash
./scripts/run_all_experiments.sh
```

This runs hill climber, random fuzzer, and hill climber with random restarts. Logs are written to `Lab1/`, `Lab1_Random/`, and `Lab1_RandomRestarts/`.

### Task 1 (concolic execution)

```bash
python3 scripts/run_concolic_suite.py \
  --problems-dir ~/JavaInstrumentation/RERS2020Buggy \
  --output-dir results/concolic/run \
  --time-limit-ms 300000 \
  --num-runs 5
```

### Task 2 (AFL)

```bash
./scripts/run_afl_docker.sh
```

Results are written to `results/afl/problem{N}/run{R}/`.

## Reproduce reported metrics and plots

```bash
python3 scripts/analyze_all.py
python3 scripts/plot_final_lab.py
```

Outputs:

- `results/analysis/all_runs.csv` - per-run errors and branches
- `results/analysis/stats_by_technique_problem.csv` - mean and standard deviation
- `results/figures/convergence_*.png` - convergence plots

## Layout

| Path | Contents |
|------|----------|
| `code/hill_climber/` | Hill climber (Task 1, Task 3 baseline) |
| `code/random_fuzzer/` | Random fuzzer (Task 1) |
| `code/hill_restarts/` | Hill climber + random restarts (Task 3) |
| `code/concolic/` | Concolic execution (Task 1) |
| `data/logs/` | Raw experiment log files used in the report |
| `results/analysis/` | Parsed CSV summaries |
| `results/afl/` | AFL outputs (`analyze_summary.txt` per run) |
| `results/concolic/` | Concolic convergence data |
