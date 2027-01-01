#!/usr/bin/env python3
"""Make a pipeline test plan, and check that it has passed before a release.

    test_plan.py new --traits incremental,files,history > knowledge/tests/orders_daily.csv
    test_plan.py check knowledge/tests/orders_daily.csv --for qa --version 4f2c1ab

Traits: incremental, files, api, database, stream, history (keeps old versions),
deletes, personal, model (serves machine learning).
check exits with an error when a test needed for that environment hasn't passed on
that version. Add your own rows to the plan for the business rules.
"""

import argparse
import csv
import sys
from pathlib import Path

HEADER = ["id", "needed_for", "level", "scenario", "expected", "result", "evidence", "version"]
STAGES = ["qa", "uat", "prod"]
LEVELS = {"unit", "component", "end to end", "operations", "business"}
RESULTS = {"planned", "passed", "failed", "not needed"}
# trait, id, needed for, level, scenario, expected
CASES = [
    (
        "",
        "rules",
        "qa",
        "unit",
        "Each business rule, with a case that meets it and one that doesn't",
        "Matches the result written by hand",
    ),
    (
        "",
        "odd-values",
        "qa",
        "unit",
        "Null, blank, zero, negative, duplicate and boundary-date input",
        "Handled as the mapping says",
    ),
    ("", "joins", "qa", "component", "Missing parent and repeated join key", "No rows lost or multiplied"),
    ("", "empty", "qa", "component", "Empty input", "Ends as agreed; existing data is not wiped"),
    ("", "rerun", "qa", "end to end", "The same period run twice", "Second run changes no business value"),
    (
        "",
        "crash",
        "qa",
        "end to end",
        "Job stopped halfway, then run again",
        "Same result as one clean run; nothing half published",
    ),
    (
        "",
        "bad-records",
        "qa",
        "end to end",
        "A few bad records among good ones",
        "Set aside with a reason; read = loaded + set aside + filtered",
    ),
    (
        "",
        "gate",
        "qa",
        "end to end",
        "An error quality rule fails",
        "Nothing published; consumers keep the last good version",
    ),
    (
        "",
        "schema",
        "qa",
        "end to end",
        "Source column added, removed and retyped",
        "Added as agreed; removed and retyped stop the load",
    ),
    (
        "",
        "reconcile",
        "qa",
        "end to end",
        "Output compared with the source for a closed period",
        "Within the agreed tolerance",
    ),
    ("", "access", "qa", "operations", "Read by a role without permission", "Refused, or masked"),
    (
        "",
        "old-consumers",
        "qa",
        "end to end",
        "Existing queries and exports run on the new version",
        "Still run; numbers change only where intended",
    ),
    ("", "old-data", "qa", "component", "Rows, files or messages in the previous format", "Read correctly"),
    (
        "",
        "downstream",
        "uat",
        "end to end",
        "Tables and reports that depend on this one",
        "Still build, and change only as expected",
    ),
    ("", "sign-off", "prod", "business", "Known cases and headline figures checked by the business role", "Accepted"),
    (
        "",
        "peak",
        "prod",
        "operations",
        "Peak-period volume with realistic key skew",
        "Finishes in the time allowed, at the agreed cost",
    ),
    (
        "",
        "schedule",
        "prod",
        "operations",
        "Two runs overlap, one is late, one is missed",
        "No double load; missed run handled as agreed",
    ),
    ("", "alerts", "prod", "operations", "Failure and missed run caused on purpose", "The right role is told in time"),
    (
        "",
        "rollback",
        "prod",
        "operations",
        "Previous version put back after the new one has written data",
        "It reads that data, and is restored in the time allowed",
    ),
    (
        "incremental",
        "first-load",
        "qa",
        "end to end",
        "First load into an empty target, then an incremental one",
        "Same result as one full build",
    ),
    (
        "incremental",
        "late-rows",
        "qa",
        "end to end",
        "Row arrives after its period was loaded",
        "Lands in the right period, once",
    ),
    (
        "incremental",
        "old-version",
        "qa",
        "end to end",
        "Older version of a row arrives after a newer one",
        "Newer version stays",
    ),
    (
        "incremental",
        "watermark",
        "qa",
        "end to end",
        "Load fails after reading; rows share the watermark time",
        "Watermark doesn't move; no row skipped",
    ),
    ("files", "file-twice", "qa", "end to end", "Same file delivered twice, and again under a new name", "Loaded once"),
    (
        "files",
        "file-broken",
        "qa",
        "component",
        "Cut-off file, wrong encoding, delimiter inside a value, still being written",
        "Rejected or read correctly, never partly loaded",
    ),
    ("files", "file-missing", "qa", "operations", "Expected file doesn't arrive", "Noticed by the agreed time"),
    (
        "api",
        "pages",
        "qa",
        "component",
        "Several pages, an empty page, and rows changing between pages",
        "Every row read once",
    ),
    (
        "api",
        "api-errors",
        "qa",
        "component",
        "Rate limit, timeout and expired sign-in",
        "First two retried with a limit; the last stops",
    ),
    (
        "database",
        "source-load",
        "qa",
        "operations",
        "Largest extraction against the source",
        "Source isn't slowed or locked beyond the limit",
    ),
    (
        "stream",
        "stream-restart",
        "qa",
        "end to end",
        "Consumer restarted in the middle of a batch",
        "No lost events; repeats have no effect",
    ),
    (
        "stream",
        "stream-order",
        "qa",
        "end to end",
        "Events late, out of order and repeated",
        "Windows correct within the allowed lateness",
    ),
    ("stream", "stream-lag", "prod", "operations", "Backlog after an outage", "Catches up in the time allowed"),
    (
        "history",
        "history",
        "qa",
        "end to end",
        "Value changes twice, changes back, and changes twice in one day",
        "No gaps or overlaps; one current row per key",
    ),
    (
        "deletes",
        "deletes",
        "qa",
        "end to end",
        "Row deleted in the source, then created again",
        "Flagged as deleted, then active again",
    ),
    (
        "personal",
        "personal",
        "qa",
        "operations",
        "Search logs, set-aside records, alerts and test data for personal data",
        "None in the clear",
    ),
    (
        "personal",
        "erasure",
        "prod",
        "operations",
        "One person erased, then the period rebuilt",
        "Gone from every layer and doesn't come back",
    ),
    (
        "model",
        "leakage",
        "qa",
        "component",
        "Features compared with what was known at prediction time",
        "No later information used",
    ),
]
TRAITS = sorted({case[0] for case in CASES} - {""})


def new(args):
    traits = [t.strip() for t in args.traits.split(",") if t.strip()]
    unknown = [t for t in traits if t not in TRAITS]
    if unknown:
        sys.exit(f"Unknown trait: {', '.join(unknown)}. Choose from {', '.join(TRAITS)}.")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(HEADER)
    chosen = [case for case in CASES if not case[0] or case[0] in traits]
    for case in sorted(chosen, key=lambda c: STAGES.index(c[2])):
        writer.writerow([*case[1:], "planned", "", ""])


def check(args):
    with args.file.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        absent = [name for name in HEADER if name not in (reader.fieldnames or [])]
        if absent:
            sys.exit(f"Missing header columns: {', '.join(absent)}")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                sys.exit(f"Line {reader.line_num} has the wrong number of values. Quote any value containing a comma.")
            rows.append({key: value.strip() for key, value in row.items()})
    errors, waived, later, passed = [], [], [], 0
    ids = [row["id"] for row in rows]
    errors += [f"{name or '(blank)'}: id used more than once" for name in sorted({i for i in ids if ids.count(i) > 1})]
    errors += [
        f"{case[1]}: missing from the plan. Add it, or mark it 'not needed' with a reason"
        for case in CASES
        if not case[0] and case[1] not in ids
    ]
    limit = STAGES.index(args.stage)
    for row in rows:
        label, result = row["id"] or "(blank)", row["result"]
        if row["needed_for"] not in STAGES or row["level"] not in LEVELS or result not in RESULTS:
            errors.append(f"{label}: needed_for, level or result has an unknown value")
        elif not row["scenario"] or not row["expected"]:
            errors.append(f"{label}: scenario and expected result are required")
        elif result == "not needed":
            if row["evidence"]:
                waived.append(f"{label}: {row['evidence']}")
            else:
                errors.append(f"{label}: 'not needed' requires a reason in evidence")
        elif result == "failed":
            errors.append(f"{label}: failed")
        elif STAGES.index(row["needed_for"]) > limit:
            later.append(label)
        elif result == "planned":
            errors.append(f"{label}: not run yet")
        elif not row["evidence"]:
            errors.append(f"{label}: passed without evidence, such as a test name, run or query")
        elif row["version"] != args.version:
            errors.append(f"{label}: passed on version {row['version'] or '(blank)'}, not {args.version}")
        else:
            passed += 1
    print(f"{passed} passed for {args.stage} on version {args.version}")
    if waived:
        print("Marked not needed, to confirm:\n" + "\n".join(f"- {item}" for item in waived))
    if later:
        print(f"Needed for a later environment: {', '.join(later)}")
    if errors:
        sys.exit("Fix:\n" + "\n".join(f"- {error}" for error in errors))
    print("Ready.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest="mode", required=True)
    one = modes.add_parser("new", help="print a plan as CSV")
    one.add_argument("--traits", default="", metavar="TRAIT,TRAIT")
    two = modes.add_parser("check", help="check the results")
    two.add_argument("file", type=Path)
    two.add_argument("--for", dest="stage", required=True, choices=STAGES)
    two.add_argument("--version", required=True, help="version being released, such as a commit")
    args = parser.parse_args()
    (new if args.mode == "new" else check)(args)


if __name__ == "__main__":
    main()
