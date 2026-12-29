"""Export development examples in the original English prompt format.

Only N32 rows from the training and validation groups are eligible. The
numerical labels accompany each prompt separately, never inside the messages.
This utility has no model dependencies and does not change the C++ experiment.
"""
import argparse
import csv
from collections import Counter
from itertools import groupby
import json
import math
from pathlib import Path
import sys

if __package__:
    from .reference import prompt
else:
    from reference import prompt

SOURCE = Path(__file__).resolve().parents[1] / "data" / "n32.csv"
CHOICES = [" A", " B", " C", " D", " E"]


def records(path=SOURCE):
    by_split = {"train": [], "val": []}
    seen = set()
    counts = Counter()
    with path.open(encoding="utf-8", newline="") as f:
        for key, rows in groupby(csv.DictReader(f), key=lambda r: r["id"]):
            group = list(rows)
            x, d, a = map(int, key.split("_"))
            # Mirror Case::split in src/design.hpp, including the precedence of far.
            if d >= 102:
                split = "far"
            elif x in (36, 44, 54, 64):
                split = "interior"
            elif x in (40, 60):
                split = "val"
            else:
                split = "train"
            if key in seen or [int(r["action"]) for r in group] != list(range(5)):
                raise ValueError(f"Duplicate or incomplete geometry: {key}")
            seen.add(key)
            for j, r in enumerate(group):
                if (r["split"] != split or int(r["mass_pct"]) != 5 * j
                        or (x, d, a) != tuple(int(r[k]) for k in ("x_mm", "d_mm", "a_mm"))):
                    raise ValueError(f"Inconsistent split, geometry or action: {key}")
            counts[split] += 1
            if split not in by_split:
                continue
            retention = [float(r["retention"]) for r in group]
            rewards = [float(r["reward"]) for r in group]
            if (not all(math.isfinite(s) and s > 0 for s in retention)
                    or retention[0] != 1.0
                    or rewards != [j / 4 if s >= .95 else -1. for j, s in enumerate(retention)]):
                raise ValueError(f"Invalid N32 retention or reward: {key}")
            by_split[split].append({
                "id": key, "split": split, "messages": prompt(0, x, d, a),
                "assistant_prefix": "Answer:", "completions": CHOICES,
                "mass_removed_pct": [0, 5, 10, 15, 20],
                "retention_n32": retention, "rewards": rewards,
                "best_index_n32": max(range(5), key=rewards.__getitem__),
            })
    if counts != Counter(train=840, val=120, interior=240, far=240):
        raise ValueError(f"Unexpected split counts: {counts}")
    return by_split


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split", choices=("train", "val"), default="train")
    switch = p.add_mutually_exclusive_group()
    switch.add_argument("--one", action="store_true", help="show one readable record")
    switch.add_argument("--check", action="store_true", help="check both sets without exporting")
    args = p.parse_args()
    items = records()
    if args.check:
        print("PASS: 840 train, 120 validation, 480 test geometries excluded. N32 only.")
        return
    if args.one:
        print(json.dumps(items[args.split][0], indent=2, ensure_ascii=False))
        return
    for row in items[args.split]:
        sys.stdout.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
