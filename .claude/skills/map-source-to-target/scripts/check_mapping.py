#!/usr/bin/env python3
"""Check a source-to-target mapping CSV for gaps and mistakes.

    check_mapping.py mapping.csv --source "raw.orders=id,status" --source "raw.customers=id,name" --target "order_id,status"

Exits with an error when something must be fixed. Unused source columns and
assumed rules are listed for information.
"""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

HEADER = [
    "target_column",
    "target_type",
    "source_table",
    "source_column",
    "source_type",
    "rule_type",
    "transformation",
    "empty_handling",
    "status",
]
RULES = {"direct", "convert", "derive", "lookup", "aggregate", "constant", "generated"}


def names(text):
    return [name.strip() for name in text.split(",") if name.strip()]


def check(rows, sources, target):
    errors, used = [], {table: set() for table in sources}
    for name, count in Counter(row["target_column"].lower() for row in rows).items():
        if count > 1:
            errors.append(f"{name or '(blank)'}: mapped {count} times")
    for row in rows:
        label, rule = row["target_column"] or "(blank)", row["rule_type"]
        if not row["target_column"] or not row["target_type"]:
            errors.append(f"{label}: target column and type are required")
        if rule not in RULES:
            errors.append(f"{label}: unknown rule_type '{rule}'")
            continue
        if rule != "direct" and not row["transformation"]:
            errors.append(f"{label}: '{rule}' needs a transformation")
        if row["status"] not in ("confirmed", "assumed"):
            errors.append(f"{label}: status must be confirmed or assumed")
        if rule in ("constant", "generated"):
            continue
        if not row["source_table"] or not row["source_column"]:
            errors.append(f"{label}: '{rule}' needs a source table and column")
            continue
        if rule == "direct" and row["source_type"].lower() != row["target_type"].lower():
            errors.append(
                f"{label}: type changes from '{row['source_type']}' to '{row['target_type']}', so use 'convert'"
            )
        if not row["empty_handling"]:
            errors.append(f"{label}: say what happens to empty values")
        table = row["source_table"].lower()
        if not sources:
            continue
        if table not in sources:
            errors.append(f"{label}: source table {row['source_table']} wasn't given with --source")
            continue
        for column in (c.strip().lower() for c in row["source_column"].split(";")):
            if column in sources[table]:
                used[table].add(column)
            else:
                errors.append(f"{label}: {row['source_table']} has no column '{column}'")
    if target:
        mapped = {row["target_column"].lower() for row in rows}
        errors += [f"{name}: target column isn't mapped" for name in target if name.lower() not in mapped]
        known = {name.lower() for name in target}
        errors += [f"{name}: not a column of the target" for name in sorted(mapped - known) if name]
    unused = [f"{table}.{column}" for table in sources for column in sources[table] if column not in used[table]]
    return errors, unused


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mapping", type=Path)
    parser.add_argument("--source", action="append", default=[], metavar="TABLE=COL,COL")
    parser.add_argument("--target", type=names, default=[], metavar="COL,COL")
    args = parser.parse_args()
    sources = {}
    for item in args.source:
        table, sign, columns = item.partition("=")
        if not sign:
            parser.error(f"use TABLE=COL,COL: {item}")
        sources[table.strip().lower()] = [name.lower() for name in names(columns)]
    with args.mapping.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [name for name in HEADER if name not in (reader.fieldnames or [])]
        if missing:
            sys.exit(f"Missing header columns: {', '.join(missing)}")
        rows = []
        for raw in reader:
            if None in raw or None in raw.values():
                sys.exit(f"Line {reader.line_num} has the wrong number of values. Quote any value containing a comma.")
            rows.append({name: raw[name].strip() for name in HEADER})
    if not rows:
        sys.exit("The mapping has no rows.")
    errors, unused = check(rows, sources, args.target)
    print(
        "Rules: " + ", ".join(f"{k or '(blank)'} {n}" for k, n in Counter(r["rule_type"] for r in rows).most_common())
    )
    print("Assumed, to confirm: " + (", ".join(r["target_column"] for r in rows if r["status"] == "assumed") or "none"))
    if sources:
        print("Source columns not used: " + (", ".join(unused) or "none"))
    if errors:
        sys.exit("Fix:\n" + "\n".join(f"- {error}" for error in errors))
    print("No problems found.")


if __name__ == "__main__":
    main()
