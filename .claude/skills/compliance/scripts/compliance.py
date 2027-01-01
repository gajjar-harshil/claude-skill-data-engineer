#!/usr/bin/env python3
"""Work out which rules may apply to a project, and keep their controls up to date.

    compliance.py questions                 print the facts to establish
    compliance.py country IN brazil         show the law listed for a country, by code or name
    compliance.py assess                    what applies, what doesn't, what is unknown
    compliance.py register                  add the needed controls to the register
    compliance.py status                    fail on gaps, missing proof and overdue checks

Reads knowledge/compliance/facts.json and knowledge/compliance/register.csv.
This is a planning aid. The responsible legal or privacy role decides what applies.
"""

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

from find_countries import REGIONS

CATALOGUE = json.loads((Path(__file__).resolve().parent.parent / "catalogue.json").read_text(encoding="utf-8"))
WORLD = json.loads((Path(__file__).resolve().parent.parent / "countries.json").read_text(encoding="utf-8"))
COUNTRIES = WORLD["countries"]
FOLDER = Path("knowledge/compliance")
HEADER = ["control", "title", "required_by", "status", "evidence", "owner_role", "last_checked", "next_check", "note"]
STATUSES = {"gap", "implemented", "accepted", "n/a"}
STALE_DAYS = 180
PLACES = ["organisation", "people", "storage"]
EEA = set(
    "AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE IS LI NO GP GF MQ RE YT".split()
)
COVERED = EEA | {"IN", "GB", "US"}
NO_LAW = {"no general law found", "bill only"}
ONLY_IN = {
    "IN": [
        "india_link",
        "india_payment_data",
        "rbi_regulated",
        "sebi_regulated",
        "irdai_regulated",
        "abdm_participant",
        "india_operations",
    ],
    "US": ["california_business", "us_health_entity", "us_federal"],
}


def countries_of(data):
    """Return ({place: set of codes}, complete). Exits on codes that can't be right."""
    given = data.get("countries") or {}
    if not isinstance(given, dict) or set(given) - set(PLACES):
        sys.exit(f"countries must hold only: {', '.join(PLACES)}")
    places = {}
    for place in PLACES:
        codes = given.get(place, [])
        if not isinstance(codes, list) or not all(isinstance(c, str) for c in codes):
            sys.exit(f"countries.{place} must be a list of codes")
        places[place] = {c if c == "unknown" else c.upper() for c in codes}
        for code in places[place] - {"unknown"}:
            if len(code) != 2 or not code.isalpha() or code in ("EU", "UK"):
                sys.exit(
                    f"countries.{place}: '{code}' isn't a two-letter country code (GB for the UK, and each EU country by itself)"
                )
    return places, all(places[p] and "unknown" not in places[p] for p in PLACES)


def from_countries(data, answers):
    """Fill facts that follow from the countries, and refuse contradictions."""
    places, complete = countries_of(data)
    near = places["organisation"] | places["people"]
    everywhere = near | places["storage"]
    yes = {"india_link": "IN" in everywhere, "eu_link": bool(near & EEA), "uk_link": "GB" in near}
    for fact, value in yes.items():
        if value and answers[fact] == "no":
            sys.exit(f"{fact} is 'no', but the countries say otherwise. Correct one of them.")
        if answers[fact] == "unknown" and (value or complete):
            answers[fact] = "yes" if value else "no"
    others = {
        code
        for code in everywhere - COVERED - {"unknown"}
        if code in COUNTRIES and COUNTRIES[code]["status"] not in NO_LAW
    }
    if others or complete:
        answers["other_country_law"] = "yes" if others else "no"
    if complete:
        for country, facts in ONLY_IN.items():
            for fact in facts:
                if country not in everywhere and answers[fact] == "unknown":
                    answers[fact] = "no"
    return places, complete


def check_regions(data, answers, places, needed):
    """Return problems with the planned storage regions."""
    plan = data.get("regions") or []
    if not isinstance(plan, list) or not all(
        isinstance(r, dict) and r.get("use") and r.get("region") and r.get("country") for r in plan
    ):
        return ["regions must be a list of entries with use, region and country"]
    errors = []
    for item in plan:
        label, country = f"{item['use']} in {item['region']}", str(item["country"]).upper()
        known = REGIONS.get(str(item["region"]).lower())
        if known and known != country:
            errors.append(f"{label}: this region is in {known}, not {country}")
            country = known
        if country not in places["storage"]:
            errors.append(f"{label}: add {country} to countries.storage, or change the region")
        if answers["india_payment_data"] == "yes" and country != "IN" and item["use"] != "processing":
            errors.append(
                f"{label}: RBI payment data is stored only in India. Move it, or have the responsible role confirm an exception"
            )
    if {"C12", "C13"} & set(needed):
        missing = [use for use in ("primary", "backup", "logs") if use not in {item["use"] for item in plan}]
        if missing:
            errors.append(f"storage region not decided for: {', '.join(missing)}")
    return errors


def not_covered(data, places):
    """Countries without detailed rules here whose law hasn't been confirmed at the source."""
    if (data.get("answers") or {}).get("personal_data") == "no":
        return []
    known = data.get("other_laws") or {}
    done = {
        code.upper()
        for code, item in known.items()
        if isinstance(item, dict)
        and item.get("finding")
        and item.get("source")
        and parse_day(str(item.get("checked", "")))
    }
    return sorted(set().union(*places.values()) - COVERED - {"unknown"} - done)


def load_facts():
    path = FOLDER / "facts.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(f"{path} not found. Start with the 'questions' command, and run this from the project root.")
    except ValueError as error:
        sys.exit(f"{path} is not valid JSON: {error}")
    answers = data.get("answers", {}) if isinstance(data, dict) else {}
    unknown = sorted(set(answers) - set(CATALOGUE["facts"]))
    if unknown:
        sys.exit(f"Unknown facts: {', '.join(unknown)}")
    wrong = [name for name, value in answers.items() if value not in ("yes", "no", "unknown")]
    if wrong:
        sys.exit(f"Answer yes, no or unknown: {', '.join(wrong)}")
    full = {name: answers.get(name, "unknown") for name in CATALOGUE["facts"]}
    return data, full, *from_countries(data, full)


def assess(answers):
    """Return {framework: 'applies' | 'watch' | 'unclear' | 'no'}."""
    result = {}
    for name, framework in CATALOGUE["frameworks"].items():
        values = [answers[fact] for fact in framework["needs"]]
        result[name] = (
            "no"
            if "no" in values
            else "unclear"
            if "unknown" in values
            else "watch"
            if framework["status"] in ("draft", "proposed")
            else "applies"
        )
    return result


def needed_controls(result):
    return {
        name: [f for f in control["frameworks"] if result[f] == "applies"]
        for name, control in CATALOGUE["controls"].items()
        if any(result[f] == "applies" for f in control["frameworks"])
    }


def parse_day(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def describe(code):
    item = COUNTRIES.get(code)
    if not item:
        return f"{code}: not in the list. Research it from official sources."
    law = item["law"] or ("see " + COUNTRIES[item["see"]]["name"] if item.get("see") else "law name not listed")
    text = f"{code} {item['name']}: {item['status']}. {law}" + (f" ({item['year']})" if item["year"] else "")
    text += f". Authority: {item['authority']}" if item["authority"] else ""
    text += {"yes": ". EU transfers: adequacy decision", "partly": ". EU transfers: partial adequacy"}.get(
        item["eu_adequate"], ""
    )
    if not item["sources_agree"]:
        text += ". NOT CONFIRMED BY BOTH SOURCES"
    return f"{text}. {item['profile']}"


def find_country(text):
    """Return matching codes for a code or part of a name."""
    wanted = text.strip().lower()
    if wanted.upper() in COUNTRIES:
        return [wanted.upper()]
    return [code for code, item in COUNTRIES.items() if wanted in item["name"].lower()]


def show(data, answers, result, today, places, complete):
    frameworks = CATALOGUE["frameworks"]
    print(
        "COUNTRIES: "
        + "; ".join(f"{place}: {', '.join(sorted(codes)) or 'not asked'}" for place, codes in places.items())
    )
    if not complete:
        print("Countries are incomplete, so this list may miss laws. Ask the user.")
    for code in not_covered(data, places):
        print(
            f"CONFIRM AT SOURCE: {code}. Read its law and record the finding under other_laws (references/countries.md)."
        )
    for code in sorted(set().union(*places.values()) - {"unknown"}):
        print(f"- {describe(code)}")
    dates = "; ".join(f"{name}, {day}" for name, day in WORLD["sources"].items())
    print(f"  Country list: {dates}. A summary, not legal advice.")
    plan = data.get("regions") or []
    print(
        "REGIONS: "
        + (
            "; ".join(f"{r.get('use')}: {r.get('region')} ({r.get('country')})" for r in plan if isinstance(r, dict))
            or "not decided"
        )
    )
    for problem in check_regions(data, answers, places, needed_controls(result)):
        print(f"REGION PROBLEM: {problem}")
    if "US" in places["people"] | places["organisation"]:
        print("United States: only HIPAA and California are covered. Ask which states and sectors.")
    if (places["people"] | places["organisation"]) & EEA:
        print("EU/EEA: national laws can add to GDPR. Check each country.")
    for state, title in (
        ("applies", "LIKELY APPLIES"),
        ("unclear", "UNCLEAR, needs an answer"),
        ("watch", "WATCH, not binding yet"),
    ):
        names = [name for name, value in result.items() if value == state]
        print(f"\n{title}: {'none' if not names else ''}")
        for name in names:
            item = frameworks[name]
            because = ", ".join(f"{fact}={answers[fact]}" for fact in item["needs"])
            print(f"- {item['name']} [{name}; {item['kind']}; {item['status']}] because {because}")
            print(f"  {item['note']}")
            age = (today - date.fromisoformat(item["checked"])).days
            if item["verified"] in ("not checked", "secondary") or age > STALE_DAYS:
                print(f"  CONFIRM AT SOURCE (basis: {item['verified']}, {item['checked']}): {item['source']}")
    print("\nDOES NOT APPLY: " + (", ".join(name for name, value in result.items() if value == "no") or "none"))
    if not data.get("confirmed_by_role") or not parse_day(str(data.get("confirmed_on", ""))):
        print("\nNot yet confirmed by a responsible role (confirmed_by_role, confirmed_on).")


def read_register():
    path = FOLDER / "register.csv"
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != HEADER:
            sys.exit(f"{path} has an unexpected header. Expected: {','.join(HEADER)}")
        rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        sys.exit(f"{path} has a row with the wrong number of values. Quote any value containing a comma.")
    return rows


def update_register(needed):
    rows = read_register()
    known = {row["control"]: row for row in rows}
    added = []
    for name, by in needed.items():
        if name in known:
            known[name]["required_by"] = " ".join(by)
        else:
            added.append(name)
            rows.append(
                {
                    **dict.fromkeys(HEADER, ""),
                    "control": name,
                    "title": CATALOGUE["controls"][name]["title"],
                    "required_by": " ".join(by),
                    "status": "gap",
                }
            )
    for name, row in known.items():
        if name in CATALOGUE["controls"] and name not in needed:
            row["required_by"] = ""
            print(f"{name} is no longer required by any rule. Kept in the register for a decision.")
    FOLDER.mkdir(parents=True, exist_ok=True)
    with (FOLDER / "register.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, HEADER)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Added: {', '.join(added) or 'nothing'}. Controls in the register: {len(rows)}.")
    for name in added:
        item = CATALOGUE["controls"][name]
        print(f"- {name} {item['title']}: {item['do']} Proof: {item['evidence']}. Check every {item['months']} months.")


def status(data, answers, result, needed, today, places, complete):
    errors = [] if complete else ["countries of the organisation, people and storage aren't all settled"]
    errors += [
        f"{code}: law not confirmed at the source and recorded under other_laws" for code in not_covered(data, places)
    ]
    errors += check_regions(data, answers, places, needed)
    unclear = sorted(
        {
            fact
            for name, value in result.items()
            if value == "unclear"
            for fact in CATALOGUE["frameworks"][name]["needs"]
            if answers[fact] == "unknown"
        }
    )
    errors += [f"unanswered: {CATALOGUE['facts'][fact]}" for fact in unclear]
    confirmed = parse_day(str(data.get("confirmed_on", "")))
    if not data.get("confirmed_by_role") or not confirmed:
        errors.append("what applies hasn't been confirmed by a responsible role")
    elif (today - confirmed).days > 365:
        errors.append("what applies was confirmed more than a year ago")
    rows = {row["control"]: row for row in read_register()}
    for name in needed:
        title = f"{name} {CATALOGUE['controls'][name]['title']}"
        row = rows.get(name)
        if not row:
            errors.append(f"{title}: not in the register")
            continue
        state = row["status"]
        if state not in STATUSES:
            errors.append(f"{title}: unknown status '{state}'")
        elif state == "gap":
            errors.append(f"{title}: gap")
        elif not row["owner_role"]:
            errors.append(f"{title}: no owner role")
        elif state == "implemented" and not row["evidence"]:
            errors.append(f"{title}: no evidence")
        elif state in ("accepted", "n/a") and not row["note"]:
            errors.append(f"{title}: '{state}' needs a reason and who approved it in the note")
        else:
            last, due = parse_day(row["last_checked"]), parse_day(row["next_check"])
            if not last or not due:
                errors.append(f"{title}: last_checked and next_check must be dates like 2027-01-31")
            elif last > today:
                errors.append(f"{title}: last_checked is in the future")
            elif due < today:
                errors.append(f"{title}: check overdue since {due}")
    if (today - date.fromisoformat(WORLD["fetched"])).days > STALE_DAYS:
        print(f"The country list is from {WORLD['fetched']}. Refresh it with update_countries.py in the toolkit.")
    for name, value in result.items():
        item = CATALOGUE["frameworks"][name]
        if value in ("applies", "watch") and (today - date.fromisoformat(item["checked"])).days > STALE_DAYS:
            print(f"Recheck the source of {item['name']}: last looked at {item['checked']}.")
    if errors:
        sys.exit("Open:\n" + "\n".join(f"- {error}" for error in errors))
    print(f"All {len(needed)} controls have an owner, proof and a current check. This isn't a legal opinion.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["questions", "country", "assess", "register", "status"])
    parser.add_argument("names", nargs="*", help="for country: codes or names")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.action == "questions":
        for name, text in CATALOGUE["facts"].items():
            print(f"{name}: {text}")
        return
    if args.action == "country":
        if not args.names:
            parser.error("give a country code or name")
        for name in args.names:
            codes = find_country(name)
            print(
                "\n".join(describe(code) for code in codes)
                or f"{name}: not in the list. Try the English name or two-letter code."
            )
        return
    data, answers, places, complete = load_facts()
    result = assess(answers)
    needed = needed_controls(result)
    if args.action == "assess":
        show(data, answers, result, args.today, places, complete)
        print(f"Controls needed: {', '.join(needed) or 'none'}")
    elif args.action == "register":
        update_register(needed)
    else:
        status(data, answers, result, needed, args.today, places, complete)


if __name__ == "__main__":
    main()
