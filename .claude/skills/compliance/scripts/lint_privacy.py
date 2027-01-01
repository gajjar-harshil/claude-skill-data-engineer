#!/usr/bin/env python3
"""Flag likely privacy problems in SQL and Terraform files for a person to judge.

    lint_privacy.py models infra --allow-region ap-south-1

Without --allow-region, the regions in knowledge/compliance/facts.json are used.
To accept a line, end it with a comment containing: privacy-ok: <reason>
It matches text only, so it misses renamed columns and can raise false alarms.
"""

import argparse
import json
import re
import sys
from pathlib import Path

NAMES = (
    r"\b\w*(e_?mail|phone|mobile|first_?name|last_?name|full_?name|customer_?name|birth_?date|date_of_birth|dob|ssn|passport|"
    r"aadhaar|pan_(no|num|number)|card_?(no|num|number)|cvv|iban|ip_address|diagnosis)\w*\b"
)
SHARED = {"mart", "marts", "gold", "reporting", "analytics", "export", "exports", "ml", "features"}
SAFE = re.compile(r"mask|token|hmac|encrypt|redact|count\s*\(|is_|has_", re.I)
SKIP = {".git", ".terraform", "target", "dbt_packages", "node_modules", "venv", ".venv"}


def findings(path, regions):
    shared = any(part.lower() in SHARED for part in path.parts[:-1])
    for number, line in enumerate(path.read_text(errors="ignore").splitlines(), 1):
        code = re.split(r"--|//" if path.suffix == ".sql" else r"#|//", line)[0]
        if re.search(r"privacy-ok:\s*\w+", line) or not code.strip():
            continue
        if path.suffix == ".sql":
            personal = re.search(NAMES, code, re.I)
            if (
                personal
                and re.search(r"\b(md5|sha1|sha2?_?\d*|sha_?256|sha_?512|hash|farm_fingerprint)\w*\s*\(", code, re.I)
                and "hmac" not in code.lower()
            ):
                yield number, f"plain hash of '{personal[0]}' can be reversed by guessing; use a keyed hash or token"
            elif shared and personal and not SAFE.search(code):
                yield number, f"'{personal[0]}' appears in a shared layer without visible protection"
            if shared and re.search(r"\bselect\s+(\w+\.)?\*", code, re.I):
                yield number, "SELECT * in a shared layer lets new sensitive columns through"
        else:
            if re.search(
                r"acl\s*=\s*\"public-|publicly_accessible\s*=\s*true|\"(allUsers|allAuthenticatedUsers)\"", code
            ):
                yield number, "storage or database open to the public"
            if re.search(r"\b(encrypted|storage_encrypted|encryption_at_rest\w*)\s*=\s*false", code):
                yield number, "encryption switched off"
            place = re.search(r"\b(region|location)\s*=\s*\"([^\"$]+)\"", code)
            if regions and place and place[2].lower() not in regions:
                yield number, f"{place[1]} {place[2]} isn't in the allowed list"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--allow-region", action="append", default=[])
    args = parser.parse_args()
    regions, total, files = {r.lower() for r in args.allow_region}, 0, 0
    if not regions:
        try:
            plan = json.loads(Path("knowledge/compliance/facts.json").read_text()).get("regions") or []
            regions = {str(item["region"]).lower() for item in plan}
        except (OSError, ValueError, AttributeError, TypeError, KeyError):
            print("No agreed regions found, so regions weren't checked.")
    for root in args.paths:
        if not root.exists():
            parser.error(f"not found: {root}")
        for path in sorted([root] if root.is_file() else root.rglob("*")):
            if path.suffix not in (".sql", ".tf") or not path.is_file() or SKIP & set(path.parts):
                continue
            files += 1
            for number, text in findings(path, regions):
                total += 1
                print(f"{path}:{number}: {text}")
    print(f"{files} files checked, {total} possible problems.")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
