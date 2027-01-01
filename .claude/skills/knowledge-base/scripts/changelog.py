#!/usr/bin/env python3
"""Keep the history of changes to a project's data and pipelines in knowledge/changelog.md, newest first.

    changelog.py add --pipeline sales_daily --type changed --title "Returns leave net sales" --objects mart.fct_sales \\
        --what "..." --why "..." --numbers "Net sales about 2% lower from 2026-01" --approved-by "finance lead" --reference "PR 214"
    changelog.py list --pipeline sales_daily
    changelog.py list --object fct_sales --since 2026-10-01
    changelog.py list --unreleased
    changelog.py release --version 4f2c1ab
    changelog.py check

Entries are never edited or removed to hide a change. Correct one by adding another.
"""

import argparse
import re
import sys
from datetime import date
from pathlib import Path

TYPES = ["added", "changed", "fixed", "deprecated", "removed", "security", "data", "settings", "rolled back"]
FIELDS = [
    "Pipeline",
    "Type",
    "Objects",
    "What",
    "Why",
    "Effect on numbers",
    "Breaking",
    "Users must",
    "Approved by",
    "Reference",
    "Release",
]
INTRO = (
    "# Changelog\n\nEvery change to data, pipelines, definitions and settings, newest first. Add with changelog.py. "
    "To correct an entry, add a new one.\n"
)


def read(path):
    """Return the entries as dictionaries, newest first, with the text before them."""
    if not path.is_file():
        return INTRO, []
    intro, *parts = re.split(r"(?m)^(?=## )", path.read_text(encoding="utf-8"))
    found = []
    for part in parts:
        heading = part.splitlines()[0][3:].strip()
        day, _, title = heading.partition(" ")
        entry = {"date": day, "title": title.strip(), "raw": part}
        entry.update({name: value.strip() for name, value in re.findall(r"(?m)^- \*\*([^*]+):\*\*(.*)$", part)})
        found.append(entry)
    return intro, found


def problems(entries):
    found, seen = [], set()
    for entry in entries:
        label = f"{entry['date']} {entry['title']}"
        try:
            date.fromisoformat(entry["date"])
        except ValueError:
            found.append(f"{label}: heading must be '## YYYY-MM-DD title'")
        if not entry["title"]:
            found.append(f"{label}: no title")
        found += [f"{label}: {name} is empty" for name in FIELDS if not entry.get(name)]
        if entry.get("Type") and entry["Type"] not in TYPES:
            found.append(f"{label}: unknown type '{entry['Type']}'")
        if entry.get("Breaking") == "yes" and entry.get("Users must", "").lower() in ("nothing", "none"):
            found.append(f"{label}: breaking, so say what users must do")
        if label in seen:
            found.append(f"{label}: same date and title twice")
        seen.add(label)
    days = [entry["date"] for entry in entries]
    if days != sorted(days, reverse=True):
        found.append("entries aren't newest first")
    return found


def add(args):
    values = {
        "Pipeline": args.pipeline,
        "Type": args.type,
        "Objects": args.objects,
        "What": args.what,
        "Why": args.why,
        "Effect on numbers": args.numbers,
        "Breaking": "yes" if args.breaking else "no",
        "Users must": args.users_must,
        "Approved by": args.approved_by,
        "Reference": args.reference,
        "Release": "unreleased",
    }
    values = {name: " ".join(value.split()) for name, value in values.items()}
    title = " ".join(args.title.split())
    intro, entries = read(args.file)
    lines = "\n".join(f"- **{name}:** {value}" for name, value in values.items())
    raw = f"## {date.today().isoformat()} {title}\n{lines}\n\n"
    entry = {"date": date.today().isoformat(), "title": title, "raw": raw, **values}
    wrong = problems([entry])
    if any((e["date"], e["title"]) == (entry["date"], title) for e in entries):
        wrong.append("an entry with this date and title exists; use a more exact title")
    if wrong:
        sys.exit("Not added:\n" + "\n".join(f"- {item}" for item in wrong))
    args.file.parent.mkdir(parents=True, exist_ok=True)
    args.file.write_text(intro.rstrip("\n") + "\n\n" + raw + "".join(e["raw"] for e in entries), encoding="utf-8")
    print(f"Added to {args.file}: {title}")


def show(args):
    hits = []
    for entry in read(args.file)[1]:
        if args.object and args.object.lower() not in (entry.get("Objects", "") + entry["title"]).lower():
            continue
        if args.pipeline and args.pipeline.lower() not in re.split(r",\s*", entry.get("Pipeline", "").lower()):
            continue
        if (
            args.since
            and entry["date"] < args.since.isoformat()
            or args.unreleased
            and entry.get("Release") != "unreleased"
        ):
            continue
        if args.breaking and entry.get("Breaking") != "yes":
            continue
        mark = " [BREAKING]" if entry.get("Breaking") == "yes" else ""
        hits.append(
            f"- {entry['date']} {entry['title']}{mark} ({entry.get('Pipeline')}; {entry.get('Type')}; {entry.get('Objects')}; "
            f"release {entry.get('Release')}). Numbers: {entry.get('Effect on numbers')}"
        )
    print("\n".join(hits) or "Nothing found.")


def release(args):
    intro, entries = read(args.file)
    waiting = [e for e in entries if e.get("Release") == "unreleased" and (not args.title or e["title"] in args.title)]
    unknown = set(args.title) - {e["title"] for e in waiting}
    if unknown or not waiting:
        sys.exit(f"No unreleased entry{': ' + ', '.join(sorted(unknown)) if unknown else 's'}.")
    for entry in waiting:
        entry["raw"] = entry["raw"].replace(
            "- **Release:** unreleased", f"- **Release:** {args.version}, {date.today().isoformat()}"
        )
    args.file.write_text(intro + "".join(e["raw"] for e in entries), encoding="utf-8")
    print(f"Marked as released in {args.version}:\n" + "\n".join(f"- {e['title']}" for e in waiting))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--file", type=Path, default=Path("knowledge/changelog.md"))
    modes = parser.add_subparsers(dest="mode", required=True)
    p = modes.add_parser("add")
    p.add_argument(
        "--pipeline",
        required=True,
        help="exact pipeline name; separate several with commas; 'platform' if it affects all",
    )
    p.add_argument("--type", required=True, choices=TYPES)
    p.add_argument("--title", required=True, help="in words a user of the data understands")
    p.add_argument("--objects", required=True, help="tables, columns, jobs or files affected")
    p.add_argument("--what", required=True, help="before and after")
    p.add_argument("--why", required=True)
    p.add_argument("--numbers", required=True, help="effect on existing numbers and from which date, or 'none'")
    p.add_argument("--breaking", action="store_true")
    p.add_argument("--users-must", default="nothing", help="what users of the data have to do")
    p.add_argument("--approved-by", required=True, help="a role, or 'not yet approved'")
    p.add_argument("--reference", default="none", help="ticket, pull request or incident")
    p = modes.add_parser("list")
    p.add_argument("--pipeline")
    p.add_argument("--object")
    p.add_argument("--since", type=date.fromisoformat)
    p.add_argument("--unreleased", action="store_true")
    p.add_argument("--breaking", action="store_true")
    p = modes.add_parser("release", help="mark entries as live in production")
    p.add_argument("--version", required=True)
    p.add_argument(
        "--title", action="append", default=[], help="only this entry; repeat for more. Default: all unreleased"
    )
    modes.add_parser("check")
    args = parser.parse_args()
    if args.mode == "add":
        return add(args)
    if not args.file.is_file():
        sys.exit(f"No {args.file} yet. The first 'add' creates it.")
    if args.mode == "list":
        return show(args)
    if args.mode == "release":
        return release(args)
    wrong = problems(read(args.file)[1])
    if wrong:
        sys.exit("Fix:\n" + "\n".join(f"- {item}" for item in wrong))
    print("No problems found.")


if __name__ == "__main__":
    main()
