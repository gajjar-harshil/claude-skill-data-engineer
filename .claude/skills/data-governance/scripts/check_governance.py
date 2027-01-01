#!/usr/bin/env python3
"""Check a data governance register for missing or doubtful rules.

    check_governance.py knowledge/governance/orders.csv --columns "id,email,amount"

It compares names and required fields only. It doesn't read data or decide legal compliance.
"""

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

HEADER = [
    "column",
    "classification",
    "purpose",
    "protection",
    "who_can_read",
    "retention",
    "deletion",
    "owner_role",
    "status",
]
CLASSES = ["public", "internal", "confidential", "personal", "restricted"]
PROTECTION = {"none", "mask", "tokenize", "encrypt", "aggregate", "restrict", "drop"}
RESTRICTED = re.compile(
    r"ssn|passport|national_?id|aadhaar|(^|_)pan(_|$)|tax_?id|iban|card_?(no|num)|cvv|diagnos|medical|health|"
    r"biometric|fingerprint|religio|ethnic",
    re.I,
)
PERSONAL = re.compile(
    r"e?mail|phone|mobile|(first|last|full|middle|customer|contact|user|employee)_?name|address|birth|(^|_)dob(_|$)|"
    r"(^|_)ip(_|$)|device_?id|latitude|longitude|gender|salary",
    re.I,
)


def check(rows, columns):
    errors = [f"{name}: listed {n} times" for name, n in Counter(r["column"].lower() for r in rows).items() if n > 1]
    for row in rows:
        name, level = row["column"] or "(blank)", row["classification"]
        if level not in CLASSES:
            errors.append(f"{name}: unknown classification '{level}'")
            continue
        if row["protection"] not in PROTECTION:
            errors.append(f"{name}: unknown protection '{row['protection']}'")
        if row["status"] not in ("confirmed", "assumed"):
            errors.append(f"{name}: status must be confirmed or assumed")
        likely = "restricted" if RESTRICTED.search(name) else "personal" if PERSONAL.search(name) else None
        if (
            likely
            and CLASSES.index(level) < CLASSES.index(likely)
            and not (row["status"] == "confirmed" and row["purpose"])
        ):
            errors.append(
                f"{name}: looks {likely} but is classed {level}. Reclassify, or confirm it and explain under purpose"
            )
        if row["protection"] == "drop":
            continue
        required = ["owner_role"]
        if level in ("confidential", "personal", "restricted"):
            required += ["purpose", "who_can_read", "retention"]
        if level in ("personal", "restricted"):
            required.append("deletion")
            if row["protection"] == "none":
                errors.append(f"{name}: {level} data has no protection")
            if row["status"] == "assumed":
                errors.append(f"{name}: {level} data must be confirmed by its owner")
        errors += [f"{name}: {field} is missing" for field in required if not row[field]]
    if columns:
        listed = {row["column"].lower() for row in rows}
        errors += [f"{name}: not in the register" for name in columns if name.lower() not in listed]
        errors += [
            f"{name}: in the register but not in the data" for name in sorted(listed - {c.lower() for c in columns})
        ]
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("register", type=Path)
    parser.add_argument("--columns", default="", help="real column names, to find missing ones")
    args = parser.parse_args()
    with args.register.open(encoding="utf-8-sig", newline="") as handle:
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
        sys.exit("The register has no rows.")
    print(
        "Columns by class: "
        + ", ".join(f"{k or '(blank)'} {n}" for k, n in Counter(r["classification"] for r in rows).most_common())
    )
    errors = check(rows, [c.strip() for c in args.columns.split(",") if c.strip()])
    if errors:
        sys.exit("Fix:\n" + "\n".join(f"- {error}" for error in errors))
    print("No gaps found in the register. This is not a legal review.")


if __name__ == "__main__":
    main()
