# Feedback Analysis & Action Plan Status

This document summarizes the current state of the feedback remediation for the final lab submission. It compares the codebase against the requested action plan to determine what has been completed and what remains to be done.

## Task 1: Empirical Comparison

### 1. Align Hill Climber Restarts
**Status: ✅ DONE**
- **Analysis:** The baseline hill climber in `code/hill_climber/FuzzingLab.java` no longer contains restart logic. It adheres to Option A.

### 2. Discuss Trace Length, Branch Depth, and Coverage Types
**Status: ❌ NOT DONE**
- **Analysis:** There is no updated report document (e.g., PDF or Markdown report) in the repository that discusses these concepts.

### 3. Run Experiments with Proper Repetitions (N = 5)
**Status: ❌ NOT DONE**
- **Analysis:** 
  - `scripts/analyze_all.py` will correctly collect the 5 concolic runs once they are generated.
  - The `data/logs/Lab1_Random/` directory is still missing Problem 11 run 1, and Problem 14 runs 4 and 5.
  - The `data/logs/Lab1_RandomRestarts/` directory is still missing Problem 17 run 5.

### 4. Fix Concolic Execution Bugs
**Status: ✅ DONE**
- **Analysis:** In `code/concolic/ConcolicExecutionLab.java`:
  - **Inequality Support:** The `createIntExpr()` function correctly supports the `!=` operator.
  - **Formula Contradiction:** The order in `encounteredNewBranch()` has been fixed. It queries the opposite branch *before* adding the taken branch to the solver's path constraint set.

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
