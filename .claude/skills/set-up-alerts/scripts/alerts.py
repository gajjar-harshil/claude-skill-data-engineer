#!/usr/bin/env python3
"""Check a project's list of alerts, or suggest a threshold from history.

    alerts.py check knowledge/alerts.csv --pipelines orders_daily,stock_hourly
    alerts.py threshold history.csv --column rows --by-weekday

history.csv has a 'date' column (YYYY-MM-DD) and one row per run.
check exits with an error when something must be fixed.
"""

import argparse
import csv
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

HEADER = ["pipeline", "signal", "condition", "severity", "owner", "channel", "runbook", "respond_within", "tested_on"]
SIGNALS = {
    "failure",
    "missed",
    "late",
    "volume",
    "quality",
    "reconciliation",
    "rejected",
    "schema",
    "duration",
    "cost",
    "lag",
}
SEVERITIES = {"urgent", "ticket", "digest"}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def read(path, needed):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        absent = [name for name in needed if name not in (reader.fieldnames or [])]
        if absent:
            sys.exit(f"Missing header columns: {', '.join(absent)}")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                sys.exit(f"Line {reader.line_num} has the wrong number of values. Quote any value containing a comma.")
            rows.append({key: value.strip() for key, value in row.items()})
    if not rows:
        sys.exit(f"{path} has no rows.")
    return rows


def check(rows, pipelines, today, max_age):
    errors, notes, seen = [], [], set()
    for row in rows:
        label = f"{row['pipeline'] or '(blank)'} / {row['signal'] or '(blank)'}"
        for name in ("pipeline", "condition", "owner", "channel"):
            if not row[name]:
                errors.append(f"{label}: {name} is empty")
        if row["signal"] not in SIGNALS:
            errors.append(f"{label}: signal must be one of {', '.join(sorted(SIGNALS))}")
        if row["severity"] not in SEVERITIES:
            errors.append(f"{label}: severity must be urgent, ticket or digest")
        if row["severity"] == "urgent":
            errors += [
                f"{label}: an urgent alert needs {name}" for name in ("runbook", "respond_within") if not row[name]
            ]
        if "://" in row["channel"]:
            errors.append(f"{label}: channel holds a link, which may be a secret webhook. Write the channel's name")
        if "@" in row["owner"]:
            errors.append(f"{label}: owner should be a role, not a person's address")
        identity = (row["pipeline"], row["signal"], row["condition"])
        if identity in seen:
            errors.append(f"{label}: listed twice with the same condition")
        seen.add(identity)
        if not row["tested_on"]:
            notes.append(f"{label}: never tested")
            continue
        try:
            tested = date.fromisoformat(row["tested_on"])
        except ValueError:
            errors.append(f"{label}: tested_on must be YYYY-MM-DD")
            continue
        if tested > today:
            errors.append(f"{label}: tested_on is in the future")
        elif (today - tested).days > max_age:
            notes.append(f"{label}: last tested {(today - tested).days} days ago")
    signals = {}
    for row in rows:
        signals.setdefault(row["pipeline"], set()).add(row["signal"])
    for name in pipelines:
        signals.setdefault(name, set())
    for name, found in sorted(signals.items()):
        if not name:
            continue
        if "failure" not in found:
            errors.append(f"{name}: no alert when it fails")
        if "missed" not in found:
            errors.append(f"{name}: no alert when it never starts")
        weak = [s for s in ("late", "volume", "quality") if s not in found]
        if weak:
            notes.append(f"{name}: nothing watches {', '.join(weak)}")
    return errors, notes


def bounds(values, width):
    """Median plus or minus a multiple of the usual spread, which one odd day can't distort."""
    middle = statistics.median(values)
    spread = 1.4826 * statistics.median(abs(v - middle) for v in values)
    margin = max(width * spread, abs(middle) * 0.05)
    return middle, middle - margin if min(values) < 0 else max(0, middle - margin), middle + margin


def threshold(args):
    history = {}
    for row in read(args.file, ["date", args.column]):
        try:
            day, value = date.fromisoformat(row["date"][:10]), float(row[args.column])
        except ValueError:
            sys.exit(f"Not a date and a number: {row['date']}, {row[args.column]}")
        history.setdefault(day, []).append(value)
    first = max(history) - timedelta(days=args.days - 1)
    recent = [(day, value) for day in sorted(history) if day >= first for value in history[day]]
    groups = {}
    for day, value in recent:
        groups.setdefault(DAYS[day.weekday()] if args.by_weekday else "All days", []).append((day, value))
    print(f"{len(recent)} runs from {recent[0][0]} to {recent[-1][0]}\n")
    print(
        "| Group | Runs | Usual | Alert below | Alert above | Past runs outside |\n| --- | --- | --- | --- | --- | --- |"
    )
    outside, short = [], []
    for name in sorted(groups, key=lambda n: DAYS.index(n) if n in DAYS else 0):
        runs = groups[name]
        if len(runs) < 8:
            short.append(f"{name} ({len(runs)})")
            continue
        middle, low, high = bounds([value for _, value in runs], args.width)
        odd = [(day, value) for day, value in runs if not low <= value <= high]
        outside += odd
        print(f"| {name} | {len(runs)} | {middle:,.0f} | {low:,.0f} | {high:,.0f} | {len(odd)} |")
    if short:
        print(f"\nToo few runs to judge, at least 8 needed: {', '.join(short)}")
    if outside:
        print("\nThese would have alerted. Were they real problems?")
        print("\n".join(f"- {day}: {value:,.0f}" for day, value in sorted(outside)[:20]))
    half = len(recent) // 2
    if half >= 8:
        before, after = (statistics.median(v for _, v in part) for part in (recent[:half], recent[half:]))
        if before and abs(after / before - 1) > 0.2:
            print(
                f"\nThe usual level moved {after / before - 1:+.0%} within this period. Use fewer --days, or recalculate often."
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest="mode", required=True)
    one = modes.add_parser("check")
    one.add_argument("file", type=Path)
    one.add_argument("--pipelines", default="", help="every scheduled pipeline, to find those with no alerts")
    one.add_argument("--today", type=date.fromisoformat, default=date.today())
    one.add_argument("--max-age", type=int, default=180, help="days before a test counts as old")
    two = modes.add_parser("threshold")
    two.add_argument("file", type=Path)
    two.add_argument("--column", required=True)
    two.add_argument("--by-weekday", action="store_true")
    two.add_argument("--days", type=int, default=90, help="how far back to look")
    two.add_argument("--width", type=float, default=4, help="higher gives fewer alerts")
    args = parser.parse_args()
    if args.mode == "threshold":
        return threshold(args)
    rows = read(args.file, HEADER)
    errors, notes = check(rows, [p.strip() for p in args.pipelines.split(",") if p.strip()], args.today, args.max_age)
    print(
        f"{len(rows)} alerts: "
        + ", ".join(f"{sum(r['severity'] == s for r in rows)} {s}" for s in ("urgent", "ticket", "digest"))
    )
    if notes:
        print("Consider:\n" + "\n".join(f"- {note}" for note in notes))
    if errors:
        sys.exit("Fix:\n" + "\n".join(f"- {error}" for error in errors))
    print("No problems found.")


if __name__ == "__main__":
    main()
