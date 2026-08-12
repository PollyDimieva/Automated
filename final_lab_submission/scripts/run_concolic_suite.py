#!/usr/bin/env python3
"""Final Lab: run concolic execution (5 runs × 6 problems, 5 min each).

Requires JAVA_INSTRUMENTATION_ROOT with lib/z3-native, mvn build, and RERS sources.
Deploys code/concolic/ConcolicExecutionLab.java into that repo before building.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ERROR_RE = re.compile(r"error_(\d+)")
SUMMARY_RE = re.compile(
    r"CONCOLIC_SUMMARY branches=(\d+) errors=(\d+) .* elapsed_ms=(\d+)"
)
PROBLEM_IDS = [11, 12, 13, 14, 15, 17]


def final_lab_root() -> Path:
    return Path(__file__).resolve().parents[1]


def ji_root() -> Path:
    env = os.environ.get("JAVA_INSTRUMENTATION_ROOT")
    if env:
        return Path(env).resolve()
    return Path.home() / "JavaInstrumentation"


def z3_config(root: Path):
    z3_native = root / "lib" / "z3-native"
    z3_jar = z3_native / "com.microsoft.z3.jar"
    if not z3_jar.exists():
        raise FileNotFoundError(f"Missing Z3 jar: {z3_jar}")
    classpath = f"target/aistr.jar:{z3_jar}:."
    java_lib = str(z3_native.resolve())
    return classpath, java_lib


def run(cmd, cwd: Path, check=True):
    p = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)}\n{p.stdout}\n{p.stderr}")
    return p.stdout


def deploy_concolic_lab(ji: Path, final_root: Path):
    src = final_root / "code" / "concolic" / "ConcolicExecutionLab.java"
    dest = ji / "src/main/java/nl/tudelft/instrumentation/concolic/ConcolicExecutionLab.java"
    if not src.exists():
        raise FileNotFoundError(src)
    shutil.copy2(src, dest)


def build_ji(ji: Path):
    run(["mvn", "clean", "package", "-DskipTests", "-q"], ji)


def find_rers_dir(ji: Path, explicit: str | None) -> Path:
    if explicit:
        p = Path(explicit).resolve()
        if (p / "Problem11.java").exists():
            return p
        raise FileNotFoundError(f"No Problem11.java in {p}")
    candidates = [
        ji / "RERS2020Buggy",
        ji / "instrumented_fuzzing",
        Path("/home/str/RERS/Reachability"),
        Path("/home/str"),
    ]
    for c in candidates:
        src = c / "Problem11.java"
        if src.exists():
            head = src.read_text(encoding="utf-8", errors="replace")[:500]
            if "instrumentation.fuzzing" in head or "instrumentation.concolic" in head:
                continue
            return c
    raise FileNotFoundError(
        "Could not find raw RERS Java sources. Pass --problems-dir (e.g. JavaInstrumentation/RERS2020Buggy)."
    )


def instrument(ji: Path, src: Path, dest: Path):
    out = run(
        [
            "java", "-cp", "target/aistr.jar",
            "nl.tudelft.instrumentation.Main",
            "--type=concolic", f"--file={src}",
        ],
        ji,
    )
    dest.write_text(out, encoding="utf-8")


def compile_problem(ji: Path, instrumented: Path, classpath: str, build_dir: Path):
    run(
        [
            "javac", "-d", str(build_dir),
            "-cp", classpath,
            str(build_dir / "Errors.java"),
            str(instrumented),
        ],
        build_dir,
    )


def run_once(ji, inst_dir, build_dir, pid, run_idx, time_limit_ms, classpath, java_lib, log_path):
    env = os.environ.copy()
    env["DYLD_LIBRARY_PATH"] = java_lib + os.pathsep + env.get("DYLD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = java_lib + os.pathsep + env.get("LD_LIBRARY_PATH", "")

    run_cp = f"{classpath}:{build_dir}:{inst_dir}"
    cmd = [
        "java",
        f"-Dconcolic.timeLimitMs={time_limit_ms}",
        f"-Dconcolic.runSeed={run_idx}",
        f"-Djava.library.path={java_lib}",
        "-cp", run_cp,
        f"Problem{pid}",
    ]
    proc = subprocess.Popen(
        cmd, cwd=str(build_dir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1, env=env,
    )

    start = time.time()
    errors: set[int] = set()
    timeline = []
    branches = ""
    wall_s = time_limit_ms // 1000 + 60

    with log_path.open("w", encoding="utf-8") as log:
        for line in proc.stdout:
            t = time.time() - start
            line = line.rstrip("\n")
            log.write(f"{t:.3f}\t{line}\n")
            for code in ERROR_RE.findall(line):
                c = int(code)
                if c not in errors:
                    errors.add(c)
                    timeline.append((pid, run_idx, round(t, 3), len(errors), c))
            m = SUMMARY_RE.search(line)
            if m:
                branches = m.group(1)

    try:
        proc.wait(timeout=wall_s)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()

    return branches, sorted(errors), timeline


def log_complete(log_path: Path) -> bool:
    if not log_path.exists():
        return False
    text = log_path.read_text(encoding="utf-8", errors="replace")
    return "CONCOLIC_SUMMARY" in text or bool(ERROR_RE.search(text))


def main():
    parser = argparse.ArgumentParser(description="Final Lab concolic suite (5×5 min)")
    parser.add_argument("--problems-dir", default="", help="Folder with Problem11.java …")
    parser.add_argument("--problem-ids", default=",".join(map(str, PROBLEM_IDS)))
    parser.add_argument("--num-runs", type=int, default=5)
    parser.add_argument("--time-limit-ms", type=int, default=300_000)
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()

    final_root = final_lab_root()
    ji = ji_root()
    if not ji.exists():
        sys.exit(f"JAVA_INSTRUMENTATION_ROOT not found: {ji}")

    deploy_concolic_lab(ji, final_root)
    if not args.skip_build:
        build_ji(ji)

    problems_dir = find_rers_dir(ji, args.problems_dir or None)
    classpath, java_lib = z3_config(ji)
    pids = [int(x) for x in args.problem_ids.split(",")]

    if args.output_dir:
        out = Path(args.output_dir).resolve()
    else:
        out = final_root / "results" / "concolic" / datetime.now().strftime("%Y%m%d_%H%M%S")
    inst = out / "instrumented"
    build = out / "build"
    logs = out / "logs"
    inst.mkdir(parents=True, exist_ok=True)
    build.mkdir(parents=True, exist_ok=True)
    logs.mkdir(parents=True, exist_ok=True)

    errors_src = final_root / "Errors.java"
    errors_build = build / "Errors.java"
    if not errors_build.exists() or errors_src.stat().st_mtime > errors_build.stat().st_mtime:
        shutil.copy2(errors_src, errors_build)

    print(f"JavaInstrumentation: {ji}")
    print(f"Problems dir: {problems_dir}")
    print(f"Time limit: {args.time_limit_ms / 1000:.0f}s × {args.num_runs} runs")
    print(f"Output: {out}")

    summary_rows = []
    convergence_rows = []

    for pid in pids:
        src = problems_dir / f"Problem{pid}.java"
        dest = inst / f"Problem{pid}.java"
        instrument(ji, src, dest)
        compile_problem(ji, dest, classpath, build)

        for run in range(1, args.num_runs + 1):
            log_path = logs / f"Problem{pid}_run{run}.log"
            if log_complete(log_path):
                print(f"Skipping Problem {pid} run {run} (log exists)")
                continue
            print(f"=== Problem {pid} run {run}/{args.num_runs} ===")
            branches, errors, timeline = run_once(
                ji, inst, build, pid, run, args.time_limit_ms, classpath, java_lib, log_path
            )
            for p, r, t, n, c in timeline:
                convergence_rows.append({
                    "problem": p, "run": r, "elapsed_s": t,
                    "unique_errors": n, "error_code": c,
                })
            summary_rows.append({
                "problem": pid,
                "run": run,
                "branches": branches or "",
                "unique_errors": len(errors),
                "error_codes": ",".join(map(str, errors)),
            })
            print(f"  branches={branches or '?'} errors={len(errors)} codes={errors[:8]}{'...' if len(errors)>8 else ''}")

    summary_path = out / "summary.csv"
    conv_path = out / "convergence.csv"
    with summary_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["problem", "run", "branches", "unique_errors", "error_codes"])
        w.writeheader()
        w.writerows(summary_rows)
    with conv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["problem", "run", "elapsed_s", "unique_errors", "error_code"])
        w.writeheader()
        w.writerows(convergence_rows)

    print(f"\nWrote {summary_path}")
    print(f"Wrote {conv_path}")


if __name__ == "__main__":
    main()
