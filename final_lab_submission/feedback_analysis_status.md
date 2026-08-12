# Feedback Analysis & Action Plan Status

This document summarizes the current state of the feedback remediation for the final lab submission. It compares the codebase against the requested action plan to determine what has been completed and what remains to be done.

## Task 1: Empirical Comparison

### 1. Align Hill Climber Restarts
**Status: ❌ NOT DONE**
- **Analysis:** The baseline hill climber in `code/hill_climber/FuzzingLab.java` still contains the restart logic with `RESTART_INTERVAL = 50` (lines 16, 277-285). Neither Option A (removing the restart logic) nor Option B (updating the report, as no report file is present/updated) has been completed.

### 2. Discuss Trace Length, Branch Depth, and Coverage Types
**Status: ❌ NOT DONE**
- **Analysis:** There is no updated report document (e.g., PDF or Markdown report) in the repository that discusses these concepts.

### 3. Run Experiments with Proper Repetitions (N = 5)
**Status: ❌ NOT DONE**
- **Analysis:** 
  - `scripts/analyze_all.py` still relies on `legacy_lab2_single_run_convergence.csv` (via the `collect_concolic_lab2()` function) rather than correctly collecting the 5 concolic runs.
  - The `data/logs/Lab1_Random/` directory is still missing Problem 11 run 1, and Problem 14 runs 4 and 5.

### 4. Fix Concolic Execution Bugs
**Status: ❌ NOT DONE**
- **Analysis:** In `code/concolic/ConcolicExecutionLab.java`:
  - **Inequality Support:** The `createIntExpr(IntExpr left_var, IntExpr right_var, String operator)` function still lacks support for the `!=` operator.
  - **Formula Contradiction:** The order in `encounteredNewBranch()` has not been swapped. It still adds the taken branch to the solver's path constraint set (`PathTracker.addToBranches(taken);`) *before* solving for the opposite branch (`PathTracker.solve(opposite, false);`).

### 5. Add Complexity Metrics to Discussion
**Status: ❌ NOT DONE**
- **Analysis:** No report document has been updated to include condition counts, branch depth, or cyclomatic complexity.

---

## Task 2: AFL Comparison

### 1. Repeat Failed and Missing AFL Experiments
**Status: ❌ NOT DONE**
- **Analysis:** The seed generator in `scripts/afl/run_afl_suite.sh` (lines 88-91) still generates numeric seeds 1 through 10 for all problems, meaning Problem 17 (which has a 20-character input alphabet) will continue to fail.

### 2. Extract and Report Numeric AFL Coverage Metrics
**Status: ⚠️ PARTIALLY DONE (Script updated, Report missing)**
- **Analysis:** `scripts/analyze_all.py` *does* contain logic to extract `bitmap_cvg` from `fuzzer_stats` or `analyze_summary.txt`. However, this metric still needs to be incorporated into the comparative analysis in the final report.

### 3. Support Subset and Convergence Claims
**Status: ❌ NOT DONE**
- **Analysis:** No updated report or matched lists of errors/traces exist in the repository to support the subset relation and convergence claims.

---

## Task 3: Improvement Study

### 1. Correct Baseline Description
**Status: ❌ NOT DONE**
- **Analysis:** The report has not been updated to accurately describe the baseline hill climber's stagnation restart behavior.

### 2. Implement a Genuine Algorithmic Improvement
**Status: ✅ DONE**
- **Analysis:** A genuine search enhancement has been successfully implemented in `code/hill_restarts/FuzzingLab.java`. 
  - It maintains a pool of high-coverage traces (`eliteTraces`) and periodically restarts from one of them (`pickRestartSeed`).
  - It incorporates a custom fitness function in `evaluateCandidate()` (`dist - 0.15 * newBranches - 0.05 * coverage`) that rewards traces covering new branches and having higher coverage, rather than relying solely on raw branch distance.
