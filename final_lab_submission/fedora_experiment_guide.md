# AISTR Final Lab 2026 — Experiment Runner Guide (Fedora)

> **Machine:** Fedora Linux  
> **Repo root:** `~/Automated/final_lab_submission` (adjust to your actual path)  
> **Assignment:** RERS Problems 11–15, 17 · 5 techniques · 5 runs × 300 s each

---

## Table of Contents

1. [Repo Readiness Audit](#1-repo-readiness-audit)
2. [System Prerequisites](#2-system-prerequisites)
3. [One-Time Setup](#3-one-time-setup)
4. [Experiment A – Java Fuzzers (Hill Climber, Random, Restarts)](#4-experiment-a--java-fuzzers)
5. [Experiment B – AFL via Docker](#5-experiment-b--afl-via-docker)
6. [Experiment C – Concolic Execution](#6-experiment-c--concolic-execution)
7. [Analysis & Plots](#7-analysis--plots)

---

## 1. Repo Readiness Audit

Quick overview of what is currently in place and what still needs attention before you run anything.

| Component | Status | Detail |
|---|---|---|
| `target/aistr.jar` | ✅ Present | 9.8 MB — no need to rebuild |
| `instrumented_fuzzing/Problem{11-17}.java` | ✅ Present | All 6 instrumented Java sources |
| `code/hill_climber/FuzzingLab.java` | ✅ Ready | Restart logic has been removed. |
| `code/random_fuzzer/FuzzingLab.java` | ✅ Ready | Random fuzzer implementation. |
| `code/hill_restarts/FuzzingLab.java` | ✅ Ready | Elite-trace pool + custom fitness. |
| `code/concolic/ConcolicExecutionLab.java` | ✅ Ready | Contains fixes for `!=` operator and correct branch-add order. |
| `scripts/run_all_experiments.sh` | ✅ Present | Orchestrates hill/random/restarts |
| `scripts/run_fuzzer_experiments.sh` | ✅ Present | Per-lab runner, N=5 baked in |
| `scripts/run_concolic_suite.py` | ✅ Present | Full 5×5-min concolic runner |
| `scripts/run_afl_docker.sh` | ✅ Present | Docker wrapper for AFL suite |
| `scripts/afl/run_afl_suite.sh` | ✅ Ready | Fixed to generate correct seeds up to 20 for Problem 17 |
| `data/logs/Lab1/` | ⚠️ Missing runs | Most `.txt` files are 33 bytes (placeholder/empty) — need real runs |
| `data/logs/Lab1_Random/` | ⚠️ Incomplete | Missing Problem 11 run 1, Problem 14 runs 4 & 5 |
| `data/logs/Lab1_RandomRestarts/` | ⚠️ Incomplete | Missing Problem 17 run 5 |
| `results/concolic/` | ⚠️ Legacy only | Only `legacy_lab2_single_run_convergence.csv` — no 5-run logs yet |
| `results/afl/` | ⚠️ Partial | Directories present but some runs likely incomplete |
| `scripts/analyze_all.py` | ✅ Ready | Uses 5-run collector for concolic automatically once logs exist. |
| `JavaInstrumentation` repo | ❓ External | Must exist at `~/JavaInstrumentation` with Z3 native libs |

---

## 2. System Prerequisites

Install the following on Fedora before running anything.

### 2.1 Java (JDK 11 or 17 recommended)

```bash
sudo dnf install -y java-17-openjdk java-17-openjdk-devel
java -version          # verify
javac -version         # verify
```

### 2.2 Maven (for Concolic — needed to rebuild JavaInstrumentation)

```bash
sudo dnf install -y maven
mvn -version           # verify
```

### 2.3 Python 3 + matplotlib

```bash
sudo dnf install -y python3 python3-pip
pip3 install --user matplotlib
python3 -c "import matplotlib; print('OK')"
```

### 2.4 Docker (for AFL)

```bash
sudo dnf install -y docker
sudo systemctl enable --now docker
sudo usermod -aG docker $USER   # log out and back in after this
docker --version                # verify
docker pull clintoncao/aistr:latest   # pre-fetch the AFL image (~1–2 GB)
```

> **Note**: On Fedora with SELinux enabled, you may need to use `--security-opt label=disable` in Docker commands or set SELinux to permissive during the AFL run.

### 2.5 Bash utilities (usually pre-installed)

```bash
sudo dnf install -y coreutils util-linux      # timeout, seq, etc.
```

---

## 3. One-Time Setup

### 3.1 Set your repo root

```bash
export FINAL_LAB_ROOT="$HOME/Automated/final_lab_submission"
# Add to ~/.bashrc to persist:
echo 'export FINAL_LAB_ROOT="$HOME/Automated/final_lab_submission"' >> ~/.bashrc
```

### 3.2 Make all scripts executable

```bash
cd "$FINAL_LAB_ROOT"
chmod +x scripts/run_all_experiments.sh \
         scripts/run_fuzzer_experiments.sh \
         scripts/run_afl_docker.sh \
         scripts/afl/run_afl_suite.sh
```

### 3.3 Clone / verify JavaInstrumentation (Concolic only)

```bash
# If not already cloned:
cd ~
git clone https://github.com/apanichella/JavaInstrumentation.git

# Verify Z3 native libraries are present:
ls ~/JavaInstrumentation/lib/z3-native/com.microsoft.z3.jar
ls ~/JavaInstrumentation/lib/z3-native/*.so    # or libz3*.so

# Set the env var (add to ~/.bashrc too):
export JAVA_INSTRUMENTATION_ROOT="$HOME/JavaInstrumentation"
```

### 3.4 Verify the RERS Java sources for concolic

```bash
ls ~/JavaInstrumentation/RERS2020Buggy/Problem11.java   # expected location
# If different path, note it — you'll pass it as --problems-dir later
```

---

## 4. Experiment A — Java Fuzzers

Runs all three Java-based techniques: **hill climber**, **random fuzzer**, and **hill climber + random restarts**.  
Each technique × 6 problems × 5 runs = 150 individual 5-minute runs (**~12.5 hours total** if run sequentially).

### 4.1 Create the output directories

The scripts expect these sibling directories of `final_lab_submission/`:

```bash
mkdir -p "$FINAL_LAB_ROOT/../Lab1"
mkdir -p "$FINAL_LAB_ROOT/../Lab1_Random"
mkdir -p "$FINAL_LAB_ROOT/../Lab1_RandomRestarts"
```

> **Note**: `config.env.sh` sets `LAB_HILL`, `LAB_RANDOM`, and `LAB_RESTARTS` relative to `FINAL_LAB_ROOT/..` — i.e., one level up from `final_lab_submission/`.

### 4.2 Run all three Java experiments

```bash
cd "$FINAL_LAB_ROOT"
./scripts/run_all_experiments.sh 2>&1 | tee run_java_experiments.log
```

This sequentially runs:
1. Hill Climber → logs to `Lab1/`
2. Random Fuzzer → logs to `Lab1_Random/`
3. Hill Restarts → logs to `Lab1_RandomRestarts/`

The script **skips already-completed runs** (checks for `=== SUMMARY` in the log), so it is safe to re-run after an interruption.

### 4.3 Copy completed logs into data/logs/

The analysis scripts read from `data/logs/`, not from the live `Lab1/` directories. After runs finish:

```bash
mkdir -p "$FINAL_LAB_ROOT/data/logs/Lab1"
mkdir -p "$FINAL_LAB_ROOT/data/logs/Lab1_Random"
mkdir -p "$FINAL_LAB_ROOT/data/logs/Lab1_RandomRestarts"

cp "$FINAL_LAB_ROOT/../Lab1/"*.txt            "$FINAL_LAB_ROOT/data/logs/Lab1/"
cp "$FINAL_LAB_ROOT/../Lab1_Random/"*.txt     "$FINAL_LAB_ROOT/data/logs/Lab1_Random/"
cp "$FINAL_LAB_ROOT/../Lab1_RandomRestarts/"*.txt "$FINAL_LAB_ROOT/data/logs/Lab1_RandomRestarts/"
```

---

## 5. Experiment B — AFL via Docker

Runs AFL on the C versions of the 6 RERS problems — 5 runs × 5 minutes each inside the `clintoncao/aistr:latest` container.

### 5.1 Prerequisites

- Docker running: `docker info` should not error
- Image pulled: `docker images | grep aistr`
- `JAVA_INSTRUMENTATION_ROOT` set (the container mounts it for the RERS C sources)

### 5.2 Verify the RERS C sources are accessible

Inside the container the script looks for `Problem11.c` in several paths under `/home/str/RERS`. Confirm the C files are present in your `JavaInstrumentation` checkout.

### 5.3 Run AFL suite

```bash
cd "$FINAL_LAB_ROOT"
./scripts/run_afl_docker.sh 2>&1 | tee run_afl.log
```

**What it does inside the container:**
- Seeds: numeric `1..10` (or `1..20` for Problem 17)
- Patches `__VERIFIER_error` to print to stderr
- Compiles with `afl-gcc`
- Runs `afl-fuzz -m none -t 2000 -d -i tests -o findings` for 300 s
- Writes `results/afl/problem{N}/run{R}/analyze_summary.txt`

Results land in `results/afl/` on your host (mounted read-write).

### 5.4 SELinux note for Fedora

If you get "permission denied" mounting volumes:

```bash
# Option 1 — add :z to mounts (relabels for SELinux):
# Edit scripts/run_afl_docker.sh — add ":z" suffix to each -v flag.

# Option 2 — temporarily set permissive (not recommended for production):
sudo setenforce 0
./scripts/run_afl_docker.sh
sudo setenforce 1
```

---

## 6. Experiment C — Concolic Execution

Requires `JavaInstrumentation` with Z3 native libraries. Runs 5 independent 5-minute concolic traces per problem.

### 6.1 Build JavaInstrumentation

```bash
cd "$JAVA_INSTRUMENTATION_ROOT"
mvn clean package -DskipTests -q
ls target/aistr.jar    # should exist after build
```

### 6.2 Run the concolic suite

```bash
cd "$FINAL_LAB_ROOT"

python3 scripts/run_concolic_suite.py \
  --problems-dir "$JAVA_INSTRUMENTATION_ROOT/RERS2020Buggy" \
  --output-dir results/concolic/run_$(date +%Y%m%d) \
  --time-limit-ms 300000 \
  --num-runs 5 \
  2>&1 | tee run_concolic.log
```

### 6.3 LD_LIBRARY_PATH for Z3 on Fedora

If you see `java.lang.UnsatisfiedLinkError: libz3java.so`, the Z3 native lib path is not on the library search path. Set it manually:

```bash
export LD_LIBRARY_PATH="$JAVA_INSTRUMENTATION_ROOT/lib/z3-native:$LD_LIBRARY_PATH"
```

---

## 7. Analysis & Plots

Once all experiment logs exist, run these two scripts to produce the final CSVs and figures.

### 7.1 Parse all logs → CSV summaries

```bash
cd "$FINAL_LAB_ROOT"
python3 scripts/analyze_all.py
```

**Outputs:**
- `results/analysis/all_runs.csv` — one row per (technique, problem, run)
- `results/analysis/stats_by_technique_problem.csv` — mean ± stdev

### 7.2 Generate plots

```bash
python3 scripts/plot_final_lab.py
```

**Outputs** (in `results/figures/`):
- `convergence_*.png` — error discovery over time per technique/problem

### 7.3 Check completion

`analyze_all.py` prints a completion table at the end:

```
=== Completion (runs with parseable results) ===
  hill_climber:   ?/30
  random_fuzzer:  ?/30
  concolic:       ?/30
  hill_restarts:  ?/30
  afl:            ?/30
```

Aim for **30/30** on all techniques.
