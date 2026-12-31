#!/usr/bin/env python3
"""Print the README speed tables from runs.csv (means of two server starts per build)."""
import collections
import csv
import pathlib

SHORT = ("bash", "python", "zfs", "summary", "mail")
runs = collections.defaultdict(list)
with open(pathlib.Path(__file__).with_name("runs.csv"), newline="") as f:
    for r in csv.DictReader(f):
        runs[r["model"], r["build"], r["prompt"]].append(r)


def mean(model, build, prompt, field):
    rows = runs[model, build, prompt]
    return sum(float(r[field]) for r in rows) / len(rows)


for model in sorted({k[0] for k in runs}):
    print(model)
    for prompt in SHORT + ("long-9k", "long-80k"):
        cells = []
        for field in ("prefill_tok_s", "decode_tok_s"):
            a, b = (mean(model, x, prompt, field) for x in ("ours", "merged"))
            cells.append(f"{field} {a:8.1f} -> {b:8.1f} ({100 * (b / a - 1):+.0f} %)")
        print(f"  {prompt:9}", "  ".join(cells))
    a, b = (sum(mean(model, x, p, "decode_tok_s") for p in SHORT) / 5 for x in ("ours", "merged"))
    print(f"  decode, mean of the five short prompts {a:.1f} -> {b:.1f} ({100 * (b / a - 1):+.0f} %)")
