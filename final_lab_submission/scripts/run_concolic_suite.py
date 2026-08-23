#!/usr/bin/env python3
"""Final Lab: run concolic execution (5 runs × 6 problems, 5 min each).

Requires JAVA_INSTRUMENTATION_ROOT with lib/z3-native, mvn build, and RERS sources.
Deploys code/concolic/ConcolicExecutionLab.java into that repo before building.
"""

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Optional, Set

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


def resolve_instrumentation_jar(root: Path) -> Path:
    def jar_has_entry(jar_path: Path, entry: str) -> bool:
        try:
            with zipfile.ZipFile(str(jar_path), "r") as zf:
                return entry in zf.namelist()
        except Exception:
            return False

    target_dir = root / "target"
    jar_candidates = [
        target_dir / "aistr.jar",
        target_dir / "JavaInstrumentation-1.0-SNAPSHOT.jar",
    ]
    existing_jars = [p for p in jar_candidates if p.exists()]
    if not existing_jars:
        raise FileNotFoundError(
            "Missing JavaInstrumentation jar. Checked: "
            + ", ".join(str(p) for p in jar_candidates)
            + ". Build JavaInstrumentation first or rerun without --skip-build."
        )

    valid_instr = [
        p for p in existing_jars if jar_has_entry(p, "nl/tudelft/instrumentation/Main.class")
    ]
    if not valid_instr:
        raise RuntimeError(
            "No valid JavaInstrumentation jar found with nl.tudelft.instrumentation.Main. "
            "Found: " + ", ".join(str(p) for p in existing_jars)
        )
    return valid_instr[0]


def z3_config(root: Path):
    aistr_jar = resolve_instrumentation_jar(root)

    z3_native = root / "lib" / "z3-native"

    def jar_has_seqsort(jar_path: Path) -> bool:
        try:
            with zipfile.ZipFile(str(jar_path), "r") as zf:
                return "com/microsoft/z3/SeqSort.class" in zf.namelist()
        except Exception:
            return False

    jar_candidates = [
        z3_native / "com.microsoft.z3.jar",
        root / "lib" / "com.microsoft.z3.jar",
        Path("/usr/share/java/com.microsoft.z3.jar"),
    ]
    existing_jars = [p for p in jar_candidates if p.exists()]
    if not existing_jars:
        raise FileNotFoundError(
            "Missing Z3 jar. Checked: " + ", ".join(str(p) for p in jar_candidates)
        )

    compatible = [p for p in existing_jars if jar_has_seqsort(p)]
    if compatible:
        z3_jar = compatible[0]
    else:
        # Fall back to first existing jar to keep behavior explicit in the error path.
        z3_jar = existing_jars[0]
        raise RuntimeError(
            "No compatible Z3 jar found (missing com.microsoft.z3.SeqSort). "
            "Found jars: " + ", ".join(str(p) for p in existing_jars)
        )

    # Keep native path consistent: prefer z3-native if it exists, else lib.
    if not z3_native.exists():
        z3_native = root / "lib"

    # Find the native Z3 JNI library directory (libz3java.so / dylib / dll).
    native_names = ("libz3java.so", "libz3java.dylib", "z3java.dll", "liblibz3java.so")
    system_jar = Path("/usr/share/java/com.microsoft.z3.jar")
    if z3_jar.resolve() == system_jar.resolve():
        # Keep distro-provided jar and JNI libs together to avoid ABI mismatches.
        native_candidates = [
            Path("/usr/lib/x86_64-linux-gnu/jni"),
            Path("/usr/lib/x86_64-linux-gnu"),
            Path("/usr/lib/jni"),
            Path("/usr/lib"),
            Path("/usr/local/lib"),
            z3_native,
            root / "lib",
        ]
    else:
        native_candidates = [
            z3_native,
            root / "lib",
            Path("/usr/lib"),
            Path("/usr/lib/x86_64-linux-gnu"),
            Path("/usr/lib/x86_64-linux-gnu/jni"),
            Path("/usr/lib/jni"),
            Path("/usr/local/lib"),
        ]
    native_dir = None
    for candidate in native_candidates:
        if any((candidate / name).exists() for name in native_names):
            native_dir = candidate
            break
    if native_dir is None:
        raise FileNotFoundError(
            "Missing Z3 native library (libz3java). Checked: "
            + ", ".join(str(p) for p in native_candidates)
        )

    # Some Z3 Java builds call loadLibrary("libz3java"), which makes the JVM
    # search for liblibz3java.so on Linux. Create a compatibility alias locally.
    if os.name == "posix":
        src = native_dir / "libz3java.so"
        alias_dir = native_dir
        alias = alias_dir / "liblibz3java.so"
        if src.exists() and not alias.exists():
            alias_dir.mkdir(parents=True, exist_ok=True)
            try:
                if alias.is_symlink() or alias.exists():
                    alias.unlink()
                os.symlink(str(src), str(alias))
            except Exception:
                shutil.copy2(str(src), str(alias))

    lib_paths = [str(native_dir.resolve())]
    parent = native_dir.parent
    if parent.exists():
        lib_paths.append(str(parent.resolve()))
    # Last-resort local dirs.
    for fallback in (root / "lib" / "z3-native", root / "lib"):
        if fallback.exists():
            lib_paths.append(str(fallback.resolve()))
    # Remove duplicates while preserving order.
    seen = set()
    lib_paths = [p for p in lib_paths if not (p in seen or seen.add(p))]

    classpath = f"{aistr_jar.resolve()}:{z3_jar.resolve()}:"
    java_lib = os.pathsep.join(lib_paths)
    return classpath, java_lib


def run(cmd, cwd: Path, check=True, env=None):
    p = subprocess.run(
        cmd,
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        env=env,
    )
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)}\n{p.stdout}\n{p.stderr}")
    return p.stdout


def deploy_concolic_lab(ji: Path, final_root: Path):
    src = final_root / "code" / "concolic" / "ConcolicExecutionLab.java"
    dest = ji / "src/main/java/nl/tudelft/instrumentation/concolic/ConcolicExecutionLab.java"
    if not src.exists():
        raise FileNotFoundError(src)
    shutil.copy2(src, dest)

    # Fail fast with a clear error if an incompatible variant was deployed.
    deployed = dest.read_text(encoding="utf-8", errors="replace")
    if "Status status = PathTracker.solve(opposite, false);" in deployed:
        raise RuntimeError(
            "Deployed ConcolicExecutionLab.java still contains an incompatible "
            "PathTracker.solve assignment. Ensure this workspace file was updated "
            "and rerun."
        )


def build_ji(ji: Path):
    env = os.environ.copy()
    # Java 16+ blocks reflective access used by older Guice/CGLIB in some Maven setups.
    env.setdefault(
        "MAVEN_OPTS",
        "--add-opens java.base/java.lang=ALL-UNNAMED "
        "--add-opens java.base/java.util=ALL-UNNAMED",
    )
    run(["mvn", "clean", "package", "-DskipTests", "-q"], ji, env=env)


def instrumentation_runtime_classpath(ji: Path) -> str:
    env = os.environ.copy()
    env.setdefault(
        "MAVEN_OPTS",
        "--add-opens java.base/java.lang=ALL-UNNAMED "
        "--add-opens java.base/java.util=ALL-UNNAMED",
    )
    cp_file = ji / "target" / "runtime.classpath"
    if not cp_file.exists() or cp_file.stat().st_size == 0:
        run(
            [
                "mvn",
                "-q",
                "-DincludeScope=runtime",
                f"-Dmdep.outputFile={cp_file}",
                "dependency:build-classpath",
            ],
            ji,
            env=env,
        )
    deps = cp_file.read_text(encoding="utf-8", errors="replace").strip()
    classes = str((ji / "target" / "classes").resolve())
    if deps:
        return classes + os.pathsep + deps
    return classes


def find_rers_dir(ji: Path, explicit: Optional[str]) -> Path:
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
    instr_cp = instrumentation_runtime_classpath(ji)
    out = run(
        [
            "java", "-cp", instr_cp,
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

    # Some distro libz3java builds expect symbols from libz3 to be preloaded.
    # Probe java_lib directories and preload the first matching libz3 on Linux.
    preload_candidates = []
    for p in java_lib.split(os.pathsep):
        if not p:
            continue
        preload_candidates.extend(
            [
                Path(p) / "libz3.so",
                Path(p) / "libz3.so.4",
            ]
        )
    for cand in preload_candidates:
        if cand.exists():
            env["LD_PRELOAD"] = str(cand) + os.pathsep + env.get("LD_PRELOAD", "")
            break
    else:
        for sys_cand in (
            Path("/usr/lib/x86_64-linux-gnu/libz3.so"),
            Path("/usr/lib/x86_64-linux-gnu/libz3.so.4"),
            Path("/usr/lib/libz3.so"),
            Path("/usr/lib/libz3.so.4"),
        ):
            if sys_cand.exists():
                env["LD_PRELOAD"] = str(sys_cand) + os.pathsep + env.get("LD_PRELOAD", "")
                break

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
        universal_newlines=True, bufsize=1, env=env,
    )

    start = time.time()
    errors: Set[int] = set()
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
