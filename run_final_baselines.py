#!/usr/bin/env python3
"""
run B0 and B1 on the test set and write a results table.

Saves results in final/final_results.csv, final/final_results.md and final/final_run_info.json.
"""
import argparse
import datetime
import hashlib
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_frozen(manifest, frozen_json):
    frozen = json.loads(Path(frozen_json).read_text())
    expected = frozen.get("manifest_sha256")
    actual = sha256(manifest)
    return expected == actual, expected, actual, frozen


def violation_type(message):
    """'track 3 (bass): notes changed' -> 'notes changed'; 'bass note 41 in bar 3 is not a chord tone' -> 'bass note is not a chord tone'."""
    m = re.sub(r"^track \d+ \([a-z]+\): ", "", message.strip())
    m = re.sub(r"\(s\)|\[.*?\]", "", m)
    m = re.sub(r"\b(in )?bars? \d+", "", m)
    m = re.sub(r"\d+", "", m)
    return re.sub(r"\s+", " ", m).strip()


def summarise(log, label, subset):
    rows = []
    groups = [("all test", subset)]
    for direction, g in subset.groupby(subset.source_style.map({"rock": "rock->jazz", "jazz": "jazz->rock"})):
        groups.append((direction, g))
    for name, g in groups:
        if g.empty:
            continue
        ok = (g.status == "OK").sum()
        violations = {}
        for p in g.problems.fillna(""):
            for part in filter(None, (s.strip() for s in p.split(";"))):
                violations[violation_type(part)] = violations.get(violation_type(part), 0) + 1
        rows.append(dict(
            method=label, subset=name, n=len(g), succeeded=int(ok), failed=int(len(g) - ok),
            success_rate=round(ok / len(g), 3),
            mean_seconds=round(g.seconds.mean(), 3), median_seconds=round(g.seconds.median(), 3),
            max_seconds=round(g.seconds.max(), 3), total_seconds=round(g.seconds.sum(), 3),
            violation_count=int(sum(violations.values())),
            violation_types="; ".join(f"{k} x{v}" for k, v in sorted(violations.items())) or "none",
            warnings=int(g.warning.fillna("").astype(bool).sum()) if "warning" in g else 0))
    return rows


def main(a):
    ok, expected, actual, frozen = check_frozen(a.manifest, a.frozen)
    print(f"manifest checksum: {'MATCHES' if ok else 'DOES NOT MATCH'} the frozen file")
    if not ok:
        print(f"  frozen : {expected}\n  actual : {actual}")
        if not a.skip_hash_check:
            raise SystemExit("Stopping: refreeze the manifest first (or pass --skip_hash_check for a dry run).")

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name in ("b0", "b1"):
        cmd = [sys.executable, f"{name}_baseline.py", "--manifest", a.manifest, "--splits", "test",
               "--include_test", "--out_dir", str(out / name)]
        print("running:", " ".join(cmd))
        r = subprocess.run(cmd)
        if r.returncode != 0:
            raise SystemExit(f"{name} run exited with code {r.returncode}")

    manifest = pd.read_csv(a.manifest)
    test_ids = set(manifest[manifest.split == "test"].case_id)
    exposed = set(a.exposed or [])
    unknown = exposed - test_ids
    if unknown:
        raise SystemExit(f"--exposed contains cases that are not in the test split: {sorted(unknown)}")

    rows = []
    for label in ("B0", "B1"):
        log = pd.read_csv(out / label.lower() / f"{label.lower()}_log.csv")
        log = log[log.case_id.isin(test_ids)]
        missing = test_ids - set(log.case_id)
        if missing:
            print(f"WARNING: {label} has no result for {sorted(missing)}")
        rows += summarise(log, label, log)
        if exposed:
            sub = log[~log.case_id.isin(exposed)]
            for r in summarise(log, label, sub):
                r["subset"] = f"unexposed ({r['subset']})"
                rows.append(r)

    res = pd.DataFrame(rows)
    res.to_csv(out / "final_results.csv", index=False)

    cols = ["method", "subset", "n", "succeeded", "success_rate", "mean_seconds", "max_seconds", "violation_count", "violation_types"]
    md = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for _, r in res.iterrows():
        md += "| " + " | ".join(str(r[c]) for c in cols) + " |\n"
    (out / "final_results.md").write_text(md)
    print("\n" + md)

    try:
        commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        commit = "unknown"
    import pretty_midi
    info = dict(date=datetime.datetime.now().isoformat(timespec="seconds"), git_commit=commit,
                manifest=a.manifest, manifest_sha256=actual, frozen_sha256=expected, checksum_matched=ok,
                n_test=len(test_ids), exposed_cases=sorted(exposed), python=platform.python_version(),
                pretty_midi=pretty_midi.__version__, machine=platform.machine(), platform=platform.platform(),
                node=platform.node(), cpu_count=__import__("os").cpu_count())
    (out / "final_run_info.json").write_text(json.dumps(info, indent=2))
    print(f"Saved {out/'final_results.csv'}, {out/'final_results.md'}, {out/'final_run_info.json'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="data/excerpt_manifest.csv")
    ap.add_argument("--frozen", default="data/manifest_frozen.json")
    ap.add_argument("--out_dir", default="final")
    ap.add_argument("--exposed", nargs="*", help="test case IDs that were seen during development")
    ap.add_argument("--skip_hash_check", action="store_true")
    main(ap.parse_args())
