#!/usr/bin/env python3
"""Download DeepSWE trajectories for a given model/reasoning-effort into a local folder.

Usage:
    python3 download_trajectories.py                          # kimi-k3 max -> ./trajectories
    python3 download_trajectories.py --model claude-opus-5 --effort xhigh --out opus5_trajectories
"""

import argparse
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

SITE = "https://deepswe.datacurve.ai"


def fetch_json(url: str):
    with urllib.request.urlopen(url) as resp:
        return json.load(resp)


def download(url: str, dest: Path) -> str | None:
    try:
        with urllib.request.urlopen(url) as resp:
            dest.write_bytes(resp.read())
        return None
    except Exception as e:
        return f"{dest.name}: {e}"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", default="kimi-k3")
    ap.add_argument("--effort", default="max", help="reasoning_effort ('none' to match null)")
    ap.add_argument("--version", default="v1.1", help="data release version")
    ap.add_argument("--out", default="trajectories", help="output directory")
    ap.add_argument("--jobs", type=int, default=12, help="parallel downloads")
    args = ap.parse_args()

    release = fetch_json(f"{SITE}/artifacts/{args.version}/release.json")
    base = release["artifact_base_url"].rstrip("/")
    pattern = release["artifact_patterns"]["trajectory"]

    index = fetch_json(f"{SITE}/artifacts/{args.version}/trials.json")
    effort = None if args.effort == "none" else args.effort
    trials = [
        r for r in index["rows"]
        if r["model"] == args.model
        and r["reasoning_effort"] == effort
        and r["has_trajectory"]
    ]
    if not trials:
        sys.exit(f"No trials found for model={args.model} effort={args.effort}")
    print(f"{len(trials)} trials for {args.model} [{args.effort}]")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    jobs = {}
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for t in trials:
            name = t["trial_name"]
            dest = out / f"{name}.json"
            if dest.exists():
                continue
            url = f"{base}/{pattern.format(trial_name=name)}"
            jobs[pool.submit(download, url, dest)] = name

        done = failures = 0
        for fut in as_completed(jobs):
            err = fut.result()
            done += 1
            if err:
                failures += 1
                print(f"FAILED {err}", file=sys.stderr)
            if done % 50 == 0:
                print(f"{done}/{len(jobs)}")

    skipped = len(trials) - len(jobs)
    print(f"done: {done - failures} downloaded, {skipped} already present, {failures} failed -> {out}/")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
