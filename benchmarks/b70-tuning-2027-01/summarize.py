"""Recompute the MS-02 results and compare the DXP summary rows. Python 3."""
import csv
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
TASKS = ("bash", "python", "zfs", "summary", "mail", "long", "deep")


def read(name, fields, expected):
    with (ROOT / name).open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    keys = [tuple(row[k] for k in fields) for row in rows]
    if len(set(keys)) != len(keys) or set(keys) != expected:
        raise ValueError(f"{name} has missing, unexpected or duplicate rows")
    return rows


def rate(rows, phase="decode"):
    tokens = "prompt_tokens" if phase == "prefill" else "output_tokens"
    return 1000 * sum(int(r[tokens]) for r in rows) / sum(float(r[phase + "_ms"]) for r in rows)


def compare(label, before, after):
    print(f"{label:32s} {before:9.2f} -> {after:9.2f} ({100 * (after / before - 1):+.1f}%)")


def muse():
    sides = ("before", "after")
    expected = {(step, side, task, seed)
                for step in ("draft", "prefill") for side in sides
                for task in TASKS for seed in ("42", "43")
                if task != "deep" or (step == "prefill" and seed == "42")}
    rows = read("muse.csv", ("step", "variant", "prompt", "seed"), expected)
    for step in ("draft", "prefill"):
        groups = [[r for r in rows if r["step"] == step and r["variant"] == side]
                  for side in sides]
        compare(step + " test, decode tok/s", *map(rate, groups))
        if step == "draft":
            for group in groups:
                accepted = sum(int(r["accepted_tokens"]) for r in group)
                proposed = sum(int(r["draft_tokens"]) for r in group)
                print(f"  {group[0]['variant']} accepted {accepted}/{proposed} ({accepted/proposed:.1%})")
            for task in TASKS[:-1]:
                compare(task + " decode tok/s", *(rate([r for r in g if r["prompt"] == task]) for g in groups))
        else:
            for task in ("long", "deep"):
                compare(task + " prefill tok/s",
                        *(rate([r for r in g if r["prompt"] == task], "prefill") for g in groups))


def qwen():
    versions = ("v22", "v23")
    tasks = ("bash", "python", "zfs", "long")
    expected = {(v, c, t, i) for v in versions for c in ("A", "B")
                for t in tasks for i in ("1", "2", "3")}
    rows = read("qwen38.csv", ("version", "card", "prompt", "repeat"), expected)
    for card in ("A", "B"):
        groups = [[r for r in rows if r["card"] == card and r["version"] == v] for v in versions]
        times = [[median(float(r["prefill_ms"]) for r in g if r["prompt"] == t) for t in tasks]
                 for g in groups]
        for task, a, b in zip(tasks, *times):
            compare(f"Qwen {card} {task} ms", a, b)
        compare(f"Qwen {card} three short inputs ms", *(sum(ts[:3]) for ts in times))
        compare(f"Qwen {card} decode tok/s", *map(rate, groups))


def inkling():
    expected = {("1", "2"), ("1", "3"), ("1", "4"), ("2", "2"), ("2", "1")}
    rows = read("inkling.csv", ("round", "dspark_max"), expected)
    for row in rows:
        if row["dspark_max"] == "2":
            continue
        base = next(r for r in rows if r["round"] == row["round"] and r["dspark_max"] == "2")
        label = f"Inkling {row['ubatch']}, max {row['dspark_max']}"
        compare(label + " long tok/s", float(base["decode_long_tok_s"]), float(row["decode_long_tok_s"]))


if __name__ == "__main__":
    muse()
    qwen()
    inkling()
