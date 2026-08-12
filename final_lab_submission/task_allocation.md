# Task Allocation Breakdown

This document divides the remaining practical code fixes and experiment reruns into two balanced sets for you and your teammate. 

Since you both will be updating the report together at the end, all the report-writing tasks (metrics extraction, theoretical discussions, etc.) are separated into a "Joint Tasks" section at the bottom.

---

## Teammate A: Java Fuzzers & Concolic Execution
**Focus:** Fixing the Java-based fuzzing and concolic logic, and running the concolic experiments.

### 1. Align Hill Climber Restarts (Code)
- **File:** `code/hill_climber/FuzzingLab.java`
- **Action:** Remove the restart logic entirely from the baseline hill climber (lines 16, 277-285) so it remains on one trace until timeout (Option A from the feedback). 

### 2. Fix Concolic Execution Bugs (Code)
- **File:** `code/concolic/ConcolicExecutionLab.java`
- **Action 1 (Inequality Support):** Update `createIntExpr(IntExpr left_var, IntExpr right_var, String operator)` to support the `!=` operator.
- **Action 2 (Formula Contradiction):** In `encounteredNewBranch()`, swap the order so that the solver queries the opposite branch *before* adding the taken branch to the solver's path constraint set.

### 3. Update Analysis Script for Concolic (Script)
- **File:** `scripts/analyze_all.py`
- **Action:** Modify the script to collect the actual logs from the new concolic runs instead of relying on the single-run `legacy_lab2_single_run_convergence.csv` (specifically update/replace the `collect_concolic_lab2()` call).

### 4. Run Concolic Experiments (Experiment)
- **Action:** Run the concolic execution suite for **5 runs per problem** to generate the necessary logs for the updated analysis script.

---

## Teammate B: AFL, Random Fuzzing, & Data Prep
**Focus:** Fixing the AFL script, running missing containerized experiments, and gathering coverage data.

### 1. Run Missing Random Fuzzer Experiments (Experiment)
- **Action:** Run the Random fuzzer to obtain the missing logs.
- **Targets:** 
  - Problem 11: Run 1
  - Problem 14: Runs 4 and 5

### 2. Fix AFL Seed Generator (Script)
- **File:** `scripts/afl/run_afl_suite.sh`
- **Action:** Update the seed generator loop (around lines 88-91) which currently hardcodes numeric seeds `1` to `10`. Problem 17 has an input alphabet of 20 characters (often A-T or 1-20). Make sure valid seeds are generated so AFL doesn't crash during the dry run.

### 3. Repeat Failed AFL Experiments (Experiment)
- **Action:** Re-run the AFL suite using the fixed script to obtain the 5 required runs for the failed problems.
- **Targets:** Problem 15 and Problem 17.

### 4. Extract AFL Coverage Metrics (Data Prep)
- **Action:** Go through the newly generated AFL `fuzzer_stats` or `analyze_summary.txt` files and extract the exact `bitmap_cvg` or `paths_total` values so they are ready for the final report.

---

## Joint Tasks (Report Updates)
*To be completed together once all code is fixed and experiments are run.*

1. **Discuss Trace Length vs. Branch Depth:** Write a paragraph distinguishing path exploration from branch coverage, and how branch depth requires larger trace lengths.
2. **Complexity Metrics:** Calculate condition counts, branch depth, and cyclomatic complexity for the evaluated problems, and add this to the discussion.
3. **AFL Subset & Convergence Claims:** Compare the exact error codes and paths covered by AFL versus other techniques to prove/disprove the subset claim with matched lists of errors. Extend the convergence discussion.
4. **Correct Baseline Description:** Ensure the final report correctly describes the chosen baseline hill climber implementation.
5. **Discuss Algorithmic Improvement:** Document the custom fitness function and the `eliteTraces` pool that was already implemented in `code/hill_restarts/FuzzingLab.java`.
