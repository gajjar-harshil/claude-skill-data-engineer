#!/usr/bin/env python3
"""Rebuild countries.json from two public sources, and show what changed.

    update_countries.py --dry-run      download and compare only
    update_countries.py                download and write

Sources: CNIL open data (the French data protection authority, Licence Ouverte)
and the Digital Privacy Regulations register (independent, run by a consultancy).
Only plain facts are kept: law name, year, status, authority and protection level.
Nothing about the project is sent.
"""

import argparse
import csv
import io
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

CNIL = "https://www.data.gouv.fr/api/1/datasets/5728c163c751df28b64e291f/"
REGISTER = "https://digitalprivacyregs.com/data/"
OUT = Path(__file__).resolve().parent.parent / "countries.json"
STATUS = {
    "inforce": "in force",
    "adopted": "adopted, not fully operating",
    "sectoral": "partial rules only",
    "bill": "bill only",
    "none": "no general law found",
}
# In the CNIL list only. French outermost regions are part of the EU; the other French territories are not.
TERRITORIES = {
    "BM": "Bermuda",
    "EH": "Western Sahara",
    "FO": "Faroe Islands",
    "GF": "French Guiana",
    "GG": "Guernsey",
    "GI": "Gibraltar",
    "GL": "Greenland",
    "GP": "Guadeloupe",
    "IM": "Isle of Man",
    "JE": "Jersey",
    "KY": "Cayman Islands",
    "MQ": "Martinique",
    "NC": "New Caledonia",
    "PF": "French Polynesia",
    "PR": "Puerto Rico",
    "PS": "Palestine",
    "RE": "Reunion",
    "TF": "French Southern Territories",
    "VA": "Vatican City",
    "XK": "Kosovo",
    "YT": "Mayotte",
}
PARENT = {"GF": "FR", "GP": "FR", "MQ": "FR", "RE": "FR", "YT": "FR", "NC": "FR", "PF": "FR", "TF": "FR", "PR": "US"}


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; country-list-update)"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def table(raw, delimiter):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), delimiter=delimiter))


def build(cnil_rows, register_rows, register):
    levels = {row["Code Pays (ISO)"].strip(): row["Niveau de protection"].strip() for row in cnil_rows}
    codes = {row["slug"]: row["iso2"].strip() for row in register_rows}
    result = {}
    for item in register["jurisdictions"]:
        code = codes.get(item["slug"], "")
        if len(code) != 2 or code == "EU":
            continue
        level = levels.get(code)
        has_law = item["status"] in ("inforce", "adopted")
        result[code] = {
            "name": item["name"],
            "status": STATUS[item["status"]],
            "law": item["primary_law"],
            "year": item["year"],
            "authority": item["authority"],
            "eu_adequate": {"Pays adéquat": "yes", "Pays en adéquation partielle": "partly"}.get(
                level, "member" if level and level.startswith("Pays membre") else "no"
            ),
            "sources_agree": bool(level) and has_law == (level != "Pas de loi"),
            "profile": item["url"],
        }
    for code, name in TERRITORIES.items():
        if code in levels and code not in result:
            level = levels[code]
            result[code] = {
                "name": name,
                "status": "no general law found" if level == "Pas de loi" else "in force",
                "law": None,
                "year": None,
                "authority": None,
                "eu_adequate": {"Pays adéquat": "yes", "Pays en adéquation partielle": "partly"}.get(level, "no"),
                "sources_agree": False,
                "profile": "https://cnil.fr/en/data-protection-around-the-world",
            }
            if code in PARENT:
                result[code]["see"] = PARENT[code]
    return dict(sorted(result.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        files = json.loads(fetch(CNIL))["resources"]
        newest = max((f for f in files if f["format"] == "csv"), key=lambda f: f["last_modified"])
        register = json.loads(fetch(REGISTER + "register.json"))
        countries = build(table(fetch(newest["url"]), ";"), table(fetch(REGISTER + "register.csv"), ","), register)
    except (OSError, KeyError, ValueError) as error:
        sys.exit(f"A source couldn't be read or has changed its format, so nothing was written: {error!r}")
    if len(countries) < 200:
        sys.exit(f"Only {len(countries)} countries found, so nothing was written. Check the sources.")
    old = json.loads(OUT.read_text(encoding="utf-8"))["countries"] if OUT.is_file() else {}
    for code in sorted(set(old) | set(countries)):
        before, after = old.get(code), countries.get(code)
        if old and before != after:
            keys = (
                [k for k in (after or {}) if (before or {}).get(k) != after[k]]
                if before and after
                else ["added" if after else "removed"]
            )
            print(f"{code} {(after or before)['name']}: {', '.join(keys)}")
            if before and after and {"status", "law"} & set(keys):
                print(f"   was: {before['status']}, {before['law']}\n   now: {after['status']}, {after['law']}")
    data = {
        "note": "Summary from public lists, not legal advice. Confirm at the official source.",
        "fetched": date.today().isoformat(),
        "sources": {
            "CNIL, data protection around the world (Licence Ouverte)": newest["last_modified"][:10],
            "Digital Privacy Regulations register, digitalprivacyregs.com": register["updated"],
        },
        "countries": countries,
    }
    print(f"{len(countries)} countries and territories. " + ("Nothing written." if args.dry_run else "Written."))
    if not args.dry_run:
        OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
