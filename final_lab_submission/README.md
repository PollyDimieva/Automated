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

Run this command from the `final_lab_submission/` directory:

```bash
./scripts/run_all_experiments.sh
```

This runs the Java fuzzers for all three experiment configurations. The most recent collected logs are in `results/Logs_FuzzingLab/`; the complete archive is `../Logs_FuzzingLab.zip`.

- `Lab1/` and `Lab1_Random/` contain the experiments for Task 1 in the assignment description.
- `Lab1_RandomRestarts/` contains Task 3, **Improving One Testing Technique**.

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
| `data/logs/` | Older raw experiment log files used in the report |
| `results/Logs_FuzzingLab/` | Most recent collected experiment logs |
| `results/analysis/` | Parsed CSV summaries |
| `results/afl/` | AFL outputs (`analyze_summary.txt` per run) |
| `results/concolic/` | Concolic convergence data |
