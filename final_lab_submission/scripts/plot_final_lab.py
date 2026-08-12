#!/usr/bin/env python3
"""Generate Final Lab convergence and comparison plots."""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROBLEMS = [11, 12, 13, 14, 15, 17]
ERROR_RE = re.compile(r"error_(\d+)")


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8", errors="replace")


def grep_new_errors(path: Path) -> list[str]:
    if not path.exists():
        return []
    try:
        p = subprocess.run(
            ["grep", "-a", "\\[NEW ERROR\\]", str(path)],
            capture_output=True,
            text=True,
            errors="replace",
        )
        return p.stdout.splitlines()
    except FileNotFoundError:
        return [ln for ln in read_text(path).splitlines() if "[NEW ERROR]" in ln]


def fuzz_convergence(lab_dir: Path, pattern: str):
    out = defaultdict(list)
    for p in PROBLEMS:
        for run in range(1, 6):
            path = lab_dir / pattern.format(p=p, run=run)
            if not path.exists():
                continue
            seen = set()
            for line in grep_new_errors(path):
                m = re.search(
                    r"\[NEW ERROR\].*elapsed[:\s=]+(\d+)s.*total[_ ]errors=(\d+)",
                    line,
                    re.I,
                )
                if m:
                    out[(p, run)].append((int(m.group(1)), int(m.group(2))))
                    continue
                m2 = re.search(r"\[NEW ERROR\].*elapsed[:\s=]+(\d+)s", line, re.I)
                if m2 and ERROR_RE.search(line):
                    elapsed = int(m2.group(1))
                    err = ERROR_RE.findall(line)[-1]
                    if err not in seen:
                        seen.add(err)
                        out[(p, run)].append((elapsed, len(seen)))
    return out


def concolic_convergence():
    out = defaultdict(list)
    csv_path = ROOT / "results" / "concolic" / "legacy_lab2_single_run_convergence.csv"
    if not csv_path.exists():
        return out
    seen_by = defaultdict(set)
    with csv_path.open() as f:
        for row in csv.DictReader(f):
            p = int(row["problem"])
            t = float(row["elapsed_s"])
            code = row["error_code"]
            if code not in seen_by[p]:
                seen_by[p].add(code)
                out[(p, 1)].append((t, len(seen_by[p])))
    return out


def afl_convergence():
    out = defaultdict(list)
    base = ROOT / "results" / "afl"
    for prob_dir in sorted(base.glob("problem*")):
        m = re.match(r"problem(\d+)", prob_dir.name)
        if not m:
            continue
        p = int(m.group(1))
        for run_dir in sorted(prob_dir.glob("run*")):
            rm = re.match(r"run(\d+)", run_dir.name)
            if not rm:
                continue
            run = int(rm.group(1))
            summary = run_dir / "analyze_summary.txt"
            if not summary.exists():
                continue
            text = summary.read_text(encoding="utf-8", errors="replace")
            seen = set()
            for line in text.splitlines():
                m2 = re.match(r"(error_\d+) found in ([\d.]+)s", line.strip())
                if not m2:
                    continue
                code = m2.group(1)
                t = float(m2.group(2))
                if code not in seen:
                    seen.add(code)
                    out[(p, run)].append((t, len(seen)))
    return out


def plot_convergence(all_data: dict, out_dir: Path):
    import matplotlib.pyplot as plt

    for technique, series in all_data.items():
        by_problem = defaultdict(list)
        for (p, _run), points in series.items():
            if points:
                by_problem[p].extend(points)
        if not by_problem:
            continue
        plt.figure(figsize=(10, 6))
        for p in sorted(by_problem):
            pts = sorted(by_problem[p])
            xs = [x[0] for x in pts]
            ys = [x[1] for x in pts]
            plt.step(xs, ys, where="post", alpha=0.55, label=f"P{p}")
        plt.xlabel("Time (s)")
        plt.ylabel("Unique errors found")
        plt.title(f"Error convergence — {technique.replace('_', ' ')}")
        plt.xlim(0, 300)
        plt.grid(alpha=0.3)
        plt.legend(ncol=3, fontsize=8)
        plt.tight_layout()
        png = out_dir / f"convergence_{technique}.png"
        plt.savefig(png, dpi=200)
        plt.close()
        print(f"Wrote {png}")


def plot_comparison_bars(stats_path: Path, out_dir: Path):
    import matplotlib.pyplot as plt

    stats = list(csv.DictReader(stats_path.open()))
    by_prob = defaultdict(dict)
    for row in stats:
        by_prob[int(row["problem"])][row["technique"]] = row

    techniques = [
        ("random_fuzzer", "Random"),
        ("hill_climber", "Hill"),
        ("concolic", "Concolic"),
        ("afl", "AFL"),
    ]
    x = range(len(PROBLEMS))
    width = 0.18
    plt.figure(figsize=(12, 6))
    for i, (tech, label) in enumerate(techniques):
        vals = []
        for p in PROBLEMS:
            r = by_prob[p].get(tech, {})
            vals.append(float(r["errors_mean"]) if r.get("errors_mean") else 0)
        offset = (i - 1.5) * width
        plt.bar([xi + offset for xi in x], vals, width, label=label)
    plt.xticks(list(x), [f"P{p}" for p in PROBLEMS])
    plt.ylabel("Mean unique errors")
    plt.title("Task 1 & 2 — mean errors per problem (5 min budget)")
    plt.legend()
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    out = out_dir / "comparison_errors_by_technique.png"
    plt.savefig(out, dpi=200)
    plt.close()
    print(f"Wrote {out}")

    plt.figure(figsize=(10, 5))
    base = [float(by_prob[p].get("hill_climber", {}).get("errors_mean") or 0) for p in PROBLEMS]
    imp = [float(by_prob[p].get("hill_restarts", {}).get("errors_mean") or 0) for p in PROBLEMS]
    w = 0.35
    plt.bar([i - w / 2 for i in x], base, w, label="Base hill climber")
    plt.bar([i + w / 2 for i in x], imp, w, label="Hill + random restarts")
    plt.xticks(list(x), [f"P{p}" for p in PROBLEMS])
    plt.ylabel("Mean unique errors")
    plt.title("Task 3 — base vs improved hill climber")
    plt.legend()
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    out = out_dir / "task3_hill_vs_restarts.png"
    plt.savefig(out, dpi=200)
    plt.close()
    print(f"Wrote {out}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default=str(ROOT / "results" / "figures"))
    args = parser.parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    all_data = {
        "hill_climber": fuzz_convergence(ROOT / "Lab1", "problem{p}_run{run}_log.txt"),
        "random_fuzzer": fuzz_convergence(ROOT / "Lab1_Random", "problem{p}_random_run{run}_log.txt"),
        "hill_restarts": fuzz_convergence(ROOT / "Lab1_RandomRestarts", "problem{p}_restarts_run{run}_log.txt"),
        "concolic": concolic_convergence(),
        "afl": afl_convergence(),
    }
    plot_convergence(all_data, out_dir)

    stats = ROOT / "results" / "analysis" / "stats_by_technique_problem.csv"
    if stats.exists():
        plot_comparison_bars(stats, out_dir)


if __name__ == "__main__":
    main()
