#!/usr/bin/env python3
"""Judge a model's predictions on unseen rows against a simple baseline.

    evaluate.py predictions.csv --kind number --baseline last_year --group region
    evaluate.py predictions.csv --kind yes-no --baseline simple_score --threshold 0.3

The CSV needs the columns 'actual' and 'predicted'. For yes-no, actual is 0 or 1
and predicted is a probability. --baseline names a column with the simple method's
predictions. Exits with 1 when the model doesn't beat the baseline.
"""

import argparse
import csv
import math
import sys
from pathlib import Path


def number_scores(rows, column):
    errors = [row[column] - row["actual"] for row in rows]
    size = sum(abs(row["actual"]) for row in rows)
    total = sum(map(abs, errors))
    return {
        "average error": total / len(rows),
        "root mean square error": math.sqrt(sum(e * e for e in errors) / len(rows)),
        "error as share of actual": total / size if size else math.nan,
        "bias": sum(errors) / len(rows),
    }


def ranking(rows, column):
    """Chance that a random yes scores above a random no (area under the ROC curve), ties counting half."""
    ordered = sorted(rows, key=lambda row: row[column])
    yes, rank_sum, i = sum(row["actual"] for row in rows), 0, 0
    while i < len(ordered):
        j = i
        while j < len(ordered) and ordered[j][column] == ordered[i][column]:
            j += 1
        rank_sum += (i + 1 + j) / 2 * sum(row["actual"] for row in ordered[i:j])
        i = j
    no = len(rows) - yes
    return (rank_sum - yes * (yes + 1) / 2) / (yes * no) if yes and no else math.nan


def yes_no_scores(rows, column, threshold):
    flagged = [row for row in rows if row[column] >= threshold]
    hits, yes = sum(row["actual"] for row in flagged), sum(row["actual"] for row in rows)
    return {
        "ranking (AUC)": ranking(rows, column),
        "probability error (Brier)": sum((row[column] - row["actual"]) ** 2 for row in rows) / len(rows),
        "flagged": len(flagged) / len(rows),
        "flagged that are right (precision)": hits / len(flagged) if flagged else math.nan,
        "cases found (recall)": hits / yes if yes else math.nan,
    }


def load(args):
    needed = ["actual", "predicted", *filter(None, (args.baseline, args.group))]
    with args.file.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        absent = [name for name in needed if name not in (reader.fieldnames or [])]
        if absent:
            sys.exit(f"Missing columns: {', '.join(absent)}")
        rows = []
        for raw in reader:
            row = {args.group: raw[args.group]} if args.group else {}
            for name in filter(None, ("actual", "predicted", args.baseline)):
                try:
                    row[name] = float(raw[name])
                    if not math.isfinite(row[name]):
                        raise ValueError
                except (TypeError, ValueError):
                    sys.exit(
                        f"Line {reader.line_num}: {name} isn't a number. Decide how to treat such rows, and count them; don't drop them silently."
                    )
            if args.kind == "yes-no" and (
                row["actual"] not in (0, 1) or any(not 0 <= row[c] <= 1 for c in ("predicted", args.baseline) if c)
            ):
                sys.exit(f"Line {reader.line_num}: actual must be 0 or 1, and predictions must lie between 0 and 1.")
            rows.append(row)
    if not rows:
        sys.exit("No rows.")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("--kind", required=True, choices=["number", "yes-no"])
    parser.add_argument("--baseline", help="column with a simple method's predictions")
    parser.add_argument("--group", help="column to compare groups by")
    parser.add_argument(
        "--threshold", type=float, default=0.5, help="yes-no: act when the probability is at least this"
    )
    args = parser.parse_args()
    rows = load(args)
    number = args.kind == "number"
    main_score = "average error" if number else "probability error (Brier)"

    def scores(part, column):
        return number_scores(part, column) if number else yes_no_scores(part, column, args.threshold)

    share = "" if number else f", {sum(r['actual'] for r in rows) / len(rows):.1%} are yes"
    print(f"{len(rows):,} rows{share}\n")
    model, simple = scores(rows, "predicted"), scores(rows, args.baseline) if args.baseline else {}
    print("| Measure | Model | Baseline |\n| --- | --- | --- |")
    for name, value in model.items():
        print(f"| {name} | {value:.4g} | {f'{simple[name]:.4g}' if simple else '-'} |")
    if not number:
        print("\n| Predicted | Rows | Average predicted | Actually yes |\n| --- | --- | --- | --- |")
        for i in range(10):
            part = [r for r in rows if i / 10 <= r["predicted"] < (i + 1) / 10 or i == 9 and r["predicted"] == 1]
            if part:
                print(
                    f"| {i * 10}-{(i + 1) * 10}% | {len(part)} | {sum(r['predicted'] for r in part) / len(part):.1%} "
                    f"| {sum(r['actual'] for r in part) / len(part):.1%} |"
                )
    if args.group:
        print(
            f"\n| {args.group} | Rows | {main_score} | "
            + ("Bias" if number else "Flagged")
            + " | Baseline |\n| --- | --- | --- | --- | --- |"
        )
        for name in sorted({row[args.group] for row in rows}):
            part = [row for row in rows if row[args.group] == name]
            own = scores(part, "predicted")
            base = f"{scores(part, args.baseline)[main_score]:.4g}" if args.baseline else "-"
            few = " (few rows)" if len(part) < 30 else ""
            print(
                f"| {name or '(blank)'} | {len(part)}{few} | {own[main_score]:.4g} | {own['bias' if number else 'flagged']:.4g} | {base} |"
            )
    if not args.baseline:
        print("\nNo baseline given, so this can't say whether the model is worth having.")
        return
    gain = 1 - model[main_score] / simple[main_score] if simple[main_score] else 0
    if model[main_score] < simple[main_score]:
        print(
            f"\nThe model's {main_score} is {gain:.1%} lower than the baseline's. Decide whether that is worth running and maintaining it."
        )
    else:
        sys.exit(f"\nThe model doesn't beat the baseline on {main_score}. Use the simple method.")


if __name__ == "__main__":
    main()
