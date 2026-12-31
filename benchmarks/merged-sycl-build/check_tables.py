"""Check the long-context and KL tables against the two CSV files (Python 3)."""
import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = {
    "Qwen4-35B-A3B": "Qwen4 35B-A3B",
    "Ornith-1.5-35B": "Ornith 1.5 35B-A3B",
    "Inkling-2-Mini": "Inkling 2 Mini",
    "Muse-Glimmer-1.5-30B": "Muse Glimmer 1.5 30B",
    "Gemma-4-31B": "Gemma 4 31B",
    "Qwen3.8-27B": "Qwen3.8 27B",
}
BUILDS = ("ours", "merged")


def read_pairs(path, fields):
    pairs = defaultdict(dict)
    with (HERE / path).open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = tuple(row[field] for field in fields)
            if row["build"] in pairs[key]:
                raise ValueError(f"Duplicate measurement for {key}")
            pairs[key][row["build"]] = row
    for key, pair in pairs.items():
        if set(pair) != set(BUILDS):
            raise ValueError(f"Missing comparison for {key}")
    return pairs


def check(line, section):
    if line not in section.splitlines():
        raise ValueError(f"README row missing or different: {line}")
    print(line)


def main():
    report = (HERE / "README.md").read_text(encoding="utf-8")
    long_section, accuracy = report.split("### Long texts", 1)[1].split("## Accuracy", 1)
    runs = read_pairs("long-context.csv", ("model", "target_tokens"))
    targets = {model: ("60000", "130000", "230000") for model in MODELS}
    targets["Qwen3.8-27B"] = ("60000", "110000")
    targets["Gemma-4-31B"] = ("60000", "130000", "180000")
    if set(runs) != {(m, t) for m in targets for t in targets[m]}:
        raise ValueError("Expected 17 input lengths across six models")
    earlier = read_pairs("ornith-gem6.csv", ("model", "target_tokens"))
    ornith = "Ornith-1.5-35B"
    if set(earlier) != {(ornith, t) for t in targets[ornith]}:
        raise ValueError("Missing or unexpected earlier Ornith input length")
    for key, pair in earlier.items():
        if (pair["merged"]["version"], runs[key]["merged"]["version"]) != ("GEM6", "GEM7"):
            raise ValueError("Check Ornith build selection")
        for row in pair.values():
            if row["prompt_tokens"] != runs[key]["ours"]["prompt_tokens"]:
                raise ValueError("Earlier Ornith input length differs")
    for pair in runs.values():
        if len({r["prompt_tokens"] for r in pair.values()}) != 1:
            raise ValueError("Input lengths differ between builds")
        if any(r["found"] != "12" or r["total"] != "12" for r in pair.values()):
            raise ValueError("Check the 12/12 statement in the report")
    for model, label in MODELS.items():
        target = max((t for m, t in runs if m == model), key=int)
        pair = runs[model, target]
        tokens = int(pair["ours"]["prompt_tokens"])
        cells = []
        for build in BUILDS:
            row = pair[build]
            cells.append(f'{int(row["prefill_tok_s"]):,} / {Decimal(row["decode_tok_s"]):.1f}')
        check(f"| {label} | {tokens:,} | {cells[0]} | {cells[1]} |", long_section)

    kl = read_pairs("accuracy.csv", ("model", "fp32_reference", "batch"))
    expected = {
        (model, reference, batch)
        for model in ("Qwen4-35B-A3B", ornith, "Inkling-2-Mini", "Muse-Glimmer-1.5-30B")
        for reference in (("1", "2") if model == "Qwen4-35B-A3B" else ("1",))
        for batch in ("2048", "4")
    }
    if set(kl) != expected:
        raise ValueError("Expected 10 pairs of KL measurements")
    for model, label in MODELS.items():
        if (model, "1", "2048") not in kl:
            continue
        cells = []
        for batch in ("2048", "4"):
            pair = kl[model, "1", batch]
            cells.append(" / ".join(f'{Decimal(pair[b]["mean_kld"]):.4f}' for b in BUILDS))
        check(f"| {label} | {cells[0]} | {cells[1]} |", accuracy)
    print("Both tables match the CSV files.")


if __name__ == "__main__":
    main()
