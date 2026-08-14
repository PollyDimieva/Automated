#!/usr/bin/env python3
"""Parse all Final Lab experiment logs and write summary CSVs + stats."""

from __future__ import annotations

import csv
import re
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
PROBLEMS = [11, 12, 13, 14, 15, 17]

SUMMARY_FUZZ_RE = re.compile(
    r"Unique branches visited(?: globally)?:\s*(\d+).*?Unique errors found:\s*(\d+)",
    re.S,
)
CONCOLIC_SUMMARY_RE = re.compile(
    r"CONCOLIC_SUMMARY branches=(\d+) errors=(\d+)"
)
ERROR_RE = re.compile(r"error_(\d+)")


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8", errors="replace")


def parse_fuzz_log(path: Path):
    text = read_text(path)
    if "hs_err_pid" in text and "=== SUMMARY" not in text:
        return None
    m = SUMMARY_FUZZ_RE.search(text)
    if m:
        return {"branches": int(m.group(1)), "errors": int(m.group(2))}
    errors = len(set(ERROR_RE.findall(text)))
    if errors == 0:
        return None
    branches = len(set(re.findall(r"\d+:(?:true|false)", text)))
    return {"branches": branches, "errors": errors}


def parse_concolic_log(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    m = CONCOLIC_SUMMARY_RE.search(text)
    if m:
        return {"branches": int(m.group(1)), "errors": int(m.group(2))}
    errors = sorted(set(int(x) for x in ERROR_RE.findall(text)))
    if not errors:
        return None
    timeline = []
    for line in text.splitlines():
        parts = line.split("\t", 1)
        if len(parts) != 2:
            continue
        try:
            t = float(parts[0])
        except ValueError:
            continue
        found = ERROR_RE.findall(parts[1])
        if found:
            timeline.append((t, int(found[-1])))
    branches = ""
    return {"branches": branches, "errors": len(errors), "error_codes": errors}


def parse_afl_summary(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    if "No fuzzer_stats" in text:
        return None
    coverage = None
    m = re.search(r"Coverage:\s*([0-9]+(?:\.[0-9]+)?)%\s*bitmap coverage", text)
    if m:
        coverage = float(m.group(1))
    else:
        # fallback: read the underlying AFL stats in run/findings/fuzzer_stats
        stats_path = path.parent / "findings" / "fuzzer_stats"
        if stats_path.exists():
            stats_text = stats_path.read_text(encoding="utf-8", errors="replace")
            m2 = re.search(r"bitmap_cvg\s+:\s+([0-9]+(?:\.[0-9]+)?)%", stats_text)
            if m2:
                coverage = float(m2.group(1))

    m = re.search(r"Found (\d+) unique errors", text)
    if m:
        return {"branches": coverage if coverage is not None else "", "errors": int(m.group(1)), "error_codes": sorted(set(ERROR_RE.findall(text))) }
    if "Found 0 unique errors" in text:
        return {"branches": coverage if coverage is not None else "", "errors": 0, "error_codes": []}
    errors = sorted(set(ERROR_RE.findall(text)))
    if errors:
        return {"branches": coverage if coverage is not None else "", "errors": len(errors), "error_codes": errors}
    return None


def collect_fuzz(technique: str, lab_dir: str, patterns: List[str]):
    rows = []
    for p in PROBLEMS:
        for run in range(1, 6):
            path = None
            for pat in patterns:
                cand = ROOT / lab_dir / pat.format(p=p, run=run)
                if cand.exists():
                    path = cand
                    break
            if path is None:
                continue
            parsed = parse_fuzz_log(path)
            if not parsed:
                continue
            rows.append({
                "technique": technique,
                "problem": p,
                "run": run,
                "branches": parsed["branches"],
                "unique_errors": parsed["errors"],
                "log_file": str(path.relative_to(ROOT)),
            })
    return rows


def collect_concolic_lab2():
    """Lab 2 single 5-minute runs (one per problem) — canonical concolic baseline."""
    csv_path = ROOT / "results" / "concolic" / "legacy_lab2_single_run_convergence.csv"
    if not csv_path.exists():
        return []
    by_problem: Dict[int, set] = defaultdict(set)
    with csv_path.open() as f:
        for row in csv.DictReader(f):
            by_problem[int(row["problem"])].add(row["error_code"])
    rows = []
    for p in PROBLEMS:
        codes = by_problem.get(p)
        if not codes:
            continue
        rows.append({
            "technique": "concolic",
            "problem": p,
            "run": 1,
            "branches": "",
            "unique_errors": len(codes),
            "log_file": str(csv_path.relative_to(ROOT)),
        })
    return rows


def collect_concolic():
    rows = []
    base = ROOT / "results" / "concolic"
    if not base.exists():
        return rows
    for run_dir in sorted(base.iterdir()):
        if not run_dir.is_dir() or run_dir.name.startswith("legacy"):
            continue
        logs = run_dir / "logs"
        if not logs.exists():
            continue
        for log in sorted(logs.glob("Problem*_run*.log")):
            m = re.match(r"Problem(\d+)_run(\d+)\.log", log.name)
            if not m:
                continue
            parsed = parse_concolic_log(log)
            if not parsed:
                continue
            rows.append({
                "technique": "concolic",
                "problem": int(m.group(1)),
                "run": int(m.group(2)),
                "branches": parsed.get("branches", ""),
                "unique_errors": parsed["errors"],
                "log_file": str(log.relative_to(ROOT)),
            })
    return rows


def collect_afl():
    rows = []
    base = ROOT / "results" / "afl"
    if not base.exists():
        return rows
    for prob_dir in sorted(base.iterdir()):
        if not prob_dir.is_dir():
            continue
        m = re.match(r"problem(\d+)", prob_dir.name)
        if not m:
            continue
        p = int(m.group(1))
        for run_dir in sorted(prob_dir.iterdir()):
            rm = re.match(r"run(\d+)", run_dir.name)
            if not rm:
                continue
            summary = run_dir / "analyze_summary.txt"
            if not summary.exists():
                continue
            parsed = parse_afl_summary(summary)
            if not parsed:
                continue
            rows.append({
                "technique": "afl",
                "problem": p,
                "run": int(rm.group(1)),
                "branches": parsed.get("branches", ""),
                "unique_errors": parsed["errors"],
                "log_file": str(summary.relative_to(ROOT)),
            })
    return rows


def write_stats(rows: List[dict], out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    per_run = out_dir / "all_runs.csv"
    with per_run.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["technique", "problem", "run", "branches", "unique_errors", "log_file"])
        w.writeheader()
        w.writerows(rows)

    stats_path = out_dir / "stats_by_technique_problem.csv"
    stats_rows = []
    by_key: Dict[Tuple, List] = {}
    for r in rows:
        key = (r["technique"], r["problem"])
        by_key.setdefault(key, []).append(r)

    def parse_numeric(value):
        if value is None or value == "":
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    for (technique, problem), items in sorted(by_key.items()):
        errs = [int(x["unique_errors"]) for x in items]
        brs = [v for v in (parse_numeric(x["branches"]) for x in items) if v is not None]
        stats_rows.append({
            "technique": technique,
            "problem": problem,
            "runs": len(items),
            "errors_mean": round(statistics.mean(errs), 2) if errs else "",
            "errors_stdev": round(statistics.pstdev(errs), 2) if len(errs) > 1 else 0,
            "branches_mean": round(statistics.mean(brs), 2) if brs else "",
            "branches_stdev": round(statistics.pstdev(brs), 2) if len(brs) > 1 else 0,
        })

    with stats_path.open("w", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["technique", "problem", "runs", "errors_mean", "errors_stdev", "branches_mean", "branches_stdev"],
        )
        w.writeheader()
        w.writerows(stats_rows)

    print(f"Wrote {per_run}")
    print(f"Wrote {stats_path}")
    return stats_rows


def main():
    rows = []
    rows += collect_fuzz("hill_climber", "data/logs/Lab1", ["problem{p}_run{run}_log.txt"])
    rows += collect_fuzz("random_fuzzer", "data/logs/Lab1_Random", ["problem{p}_random_run{run}_log.txt"])
    rows += collect_fuzz("hill_restarts", "data/logs/Lab1_RandomRestarts", ["problem{p}_restarts_run{run}_log.txt"])
    rows += collect_concolic_lab2()
    rows += collect_afl()

    out = ROOT / "results" / "analysis"
    stats = write_stats(rows, out)

    print("\n=== Completion (runs with parseable results) ===")
    for technique in ["hill_climber", "random_fuzzer", "concolic", "hill_restarts", "afl"]:
        n = sum(1 for r in rows if r["technique"] == technique)
        print(f"  {technique}: {n}/30")

    print("\n=== Stats preview ===")
    for s in stats:
        print(
            f"  {s['technique']:15s} P{s['problem']:2d}  "
            f"runs={s['runs']}  errors={s['errors_mean']}±{s['errors_stdev']}  "
            f"branches={s['branches_mean']}±{s['branches_stdev']}"
        )


if __name__ == "__main__":
    main()
