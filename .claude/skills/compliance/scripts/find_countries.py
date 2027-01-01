#!/usr/bin/env python3
"""Look for hints in a project about which countries its data relates to.

    find_countries.py .

Hints only. A cloud region shows where data is stored, not where the people or
the organisation are. Always confirm with the user. Credential files are skipped.
"""

import argparse
import os
import re
from collections import defaultdict
from pathlib import Path

REGIONS = {
    "ap-south-1": "IN",
    "ap-south-2": "IN",
    "asia-south1": "IN",
    "asia-south2": "IN",
    "centralindia": "IN",
    "southindia": "IN",
    "westindia": "IN",
    "eu-central-1": "DE",
    "europe-west3": "DE",
    "germanywestcentral": "DE",
    "eu-west-1": "IE",
    "northeurope": "IE",
    "eu-west-2": "GB",
    "europe-west2": "GB",
    "uksouth": "GB",
    "ukwest": "GB",
    "eu-west-3": "FR",
    "europe-west9": "FR",
    "francecentral": "FR",
    "eu-north-1": "SE",
    "eu-south-1": "IT",
    "westeurope": "NL",
    "europe-west4": "NL",
    "europe-west1": "BE",
    "europe-north1": "FI",
    "eu-central-2": "CH",
    "europe-west6": "CH",
    "us-east-1": "US",
    "us-east-2": "US",
    "us-west-1": "US",
    "us-west-2": "US",
    "us-central1": "US",
    "us-east1": "US",
    "us-east4": "US",
    "us-west1": "US",
    "eastus": "US",
    "eastus2": "US",
    "westus": "US",
    "westus2": "US",
    "centralus": "US",
    "ca-central-1": "CA",
    "canadacentral": "CA",
    "northamerica-northeast1": "CA",
    "ap-southeast-1": "SG",
    "asia-southeast1": "SG",
    "southeastasia": "SG",
    "ap-southeast-2": "AU",
    "australia-southeast1": "AU",
    "australiaeast": "AU",
    "ap-northeast-1": "JP",
    "asia-northeast1": "JP",
    "japaneast": "JP",
    "ap-northeast-2": "KR",
    "sa-east-1": "BR",
    "southamerica-east1": "BR",
    "brazilsouth": "BR",
    "me-central-1": "AE",
    "uaenorth": "AE",
    "me-south-1": "BH",
    "af-south-1": "ZA",
    "southafricanorth": "ZA",
}
ZONES = {
    "Asia/Kolkata": "IN",
    "Asia/Calcutta": "IN",
    "Europe/London": "GB",
    "Europe/Berlin": "DE",
    "Europe/Paris": "FR",
    "Europe/Madrid": "ES",
    "Europe/Rome": "IT",
    "Europe/Amsterdam": "NL",
    "Europe/Zurich": "CH",
    "America/New_York": "US",
    "America/Chicago": "US",
    "America/Denver": "US",
    "America/Los_Angeles": "US",
    "America/Toronto": "CA",
    "America/Sao_Paulo": "BR",
    "Asia/Singapore": "SG",
    "Asia/Dubai": "AE",
    "Asia/Tokyo": "JP",
    "Asia/Riyadh": "SA",
    "Australia/Sydney": "AU",
    "Africa/Johannesburg": "ZA",
}
TERMS = {
    r"aadhaar|gstin|\bifsc\b|\bpincode\b|\bpan_(no|number)\b": "IN",
    r"\bssn\b|\bzip_code\b": "US",
    r"\bnhs_(no|number)\b|\bsort_code\b": "GB",
    r"\bcpf\b|\bcnpj\b": "BR",
    r"\bemirates_id\b": "AE",
    r"\bnric\b": "SG",
}
MONEY = {
    "INR": "IN",
    "GBP": "GB",
    "AED": "AE",
    "SGD": "SG",
    "AUD": "AU",
    "CAD": "CA",
    "BRL": "BR",
    "JPY": "JP",
    "CHF": "CH",
    "ZAR": "ZA",
    "SAR": "SA",
}
SKIP = {
    ".git",
    ".claude",
    "knowledge",
    "node_modules",
    "venv",
    ".venv",
    "target",
    "dbt_packages",
    ".terraform",
    "__pycache__",
}
TYPES = {".tf", ".tfvars", ".yml", ".yaml", ".json", ".toml", ".cfg", ".ini", ".sql", ".py", ".md"}
SECRET = re.compile(r"profiles\.yml|secret|credential|service[-_]?account|\.env", re.I)


def any_of(words):
    return re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, words)) + r")(?![\w-])")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("."))
    args = parser.parse_args()
    checks = [
        ("storage region", any_of(REGIONS), REGIONS),
        ("time zone", any_of(ZONES), ZONES),
        ("currency", any_of(MONEY), MONEY),
    ]
    hints, seen = defaultdict(list), 0
    for folder, folders, files in os.walk(args.folder):
        folders[:] = sorted(d for d in folders if d not in SKIP)
        for name in sorted(files):
            path = Path(folder, name)
            if path.suffix not in TYPES or SECRET.search(name) or path.is_symlink() or path.stat().st_size > 1_000_000:
                continue
            seen += 1
            for number, line in enumerate(path.read_text(errors="ignore").splitlines(), 1):
                place = f"{path.relative_to(args.folder)}:{number}"
                for label, pattern, table in checks:
                    for match in pattern.finditer(line):
                        hints[table[match[1]], label].append((match[1], place))
                for pattern, country in TERMS.items():
                    if match := re.search(pattern, line, re.I):
                        hints[country, "field name"].append((match[0], place))
    print(f"{seen} files checked. Hints only, confirm with the user.")
    for (country, label), found in sorted(hints.items(), key=lambda item: (item[0][0], -len(item[1]))):
        print(f"- {country}: {label} {found[0][0]}, {len(found)} times, first at {found[0][1]}")
    if not hints:
        print("No hints found. Ask the user.")


if __name__ == "__main__":
    main()
