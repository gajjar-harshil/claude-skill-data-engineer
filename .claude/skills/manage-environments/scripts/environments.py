#!/usr/bin/env python3
"""Check environment separation and the order in which releases move up.

    environments.py check
    environments.py can-deploy --env uat --version 3f2c1ab
    environments.py record --env qa --version 3f2c1ab --result passed --by "CI"

Reads .claude/environments.json (lowest environment first) and .claude/data-guard.json.
Releases are logged in knowledge/releases.csv. It connects to nothing and deploys nothing.
"""

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ["name", "database", "source", "identity", "data", "approval", "production"]
LOG = Path("knowledge/releases.csv")
HEADER = ["time", "environment", "version", "result", "by", "note"]


def load():
    path = Path(".claude/environments.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(f"{path} not found. Create it with the manage-environments skill, and run this from the project root.")
    except ValueError as error:
        sys.exit(f"{path} is not valid JSON: {error}")
    if not isinstance(data, list) or not data or not all(isinstance(e, dict) for e in data):
        sys.exit(f"{path} must be a list of environments.")
    for env in data:
        missing = [name for name in FIELDS if name not in env]
        if missing:
            sys.exit(f"{env.get('name', 'An environment')}: missing {', '.join(missing)}")
    return data


def low(value):
    return str(value).strip().lower()


def check(envs):
    errors, notes = [], []
    for field, label in (("name", "name"), ("database", "database"), ("identity", "identity")):
        seen = {}
        for env in envs:
            if low(env[field]) in seen:
                errors.append(f"{seen[low(env[field])]} and {env['name']} share the {label} {env[field]}")
            seen.setdefault(low(env[field]), env["name"])
    production = [env for env in envs if env["production"] is True]
    if not production:
        errors.append("no environment is marked as production")
    elif production != envs[-len(production) :]:
        errors.append("production must come last in the list")
    live = {low(env["source"]) for env in production}
    targets = {low(env["database"]) for env in envs}
    for env in envs:
        if env["data"] not in ("synthetic", "masked", "real"):
            errors.append(f"{env['name']}: data must be synthetic, masked or real")
        if low(env["source"]) in targets:
            errors.append(f"{env['name']}: the source {env['source']} is also a database that pipelines write to")
        if env["production"] is True:
            if env["approval"] is not True:
                errors.append(f"{env['name']}: production must need approval")
            continue
        if env["data"] == "real":
            notes.append(
                f"{env['name']} holds real data. This needs an approved reason and production-level access rules"
            )
        if low(env["source"]) in live:
            notes.append(
                f"{env['name']} reads the live source {env['source']}. Confirm that it is read-only and approved"
            )
    try:
        guard = json.loads(Path(".claude/data-guard.json").read_text())
    except (OSError, ValueError):
        guard = {}
        errors.append(".claude/data-guard.json is missing or invalid, so the safety hook protects nothing")
    read_only = {low(x) for x in guard.get("read_only", [])}
    protected = {low(x) for x in guard.get("production", [])}
    for name in sorted({env["source"] for env in envs}):
        if low(name) not in read_only:
            errors.append(f"add the source {name} to read_only in data-guard.json")
    for env in production:
        for name in (env["name"], env["database"]):
            if low(name) not in protected:
                errors.append(f"add {name} to production in data-guard.json")
    return errors, notes


def releases():
    if not LOG.is_file():
        return []
    with LOG.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != HEADER:
            sys.exit(f"{LOG} has an unexpected header. Expected: {','.join(HEADER)}")
        return list(reader)


def can_deploy(envs, name, version):
    names = [low(env["name"]) for env in envs]
    if low(name) not in names:
        sys.exit(f"Unknown environment {name}. Known: {', '.join(env['name'] for env in envs)}")
    place = names.index(low(name))
    errors = []
    for env in envs[:place]:
        results = [
            row["result"]
            for row in releases()
            if low(row["environment"]) == low(env["name"]) and row["version"] == version
        ]
        if not results:
            errors.append(f"{version} was never released to {env['name']}")
        elif results[-1] != "passed":
            errors.append(f"the last result of {version} in {env['name']} is '{results[-1]}'")
    return envs[place], errors


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check")
    p = sub.add_parser("can-deploy")
    p.add_argument("--env", required=True)
    p.add_argument("--version", required=True, help="commit or build, never 'latest'")
    p = sub.add_parser("record")
    p.add_argument("--env", required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--result", required=True, choices=["passed", "failed", "rolled back"])
    p.add_argument("--by", required=True, help="a role or system, not a person's name")
    p.add_argument("--note", default="")
    args = parser.parse_args()
    envs = load()
    if args.action == "check":
        errors, notes = check(envs)
        print("Order: " + " > ".join(env["name"] for env in envs))
        for note in notes:
            print(f"Check: {note}.")
        if errors:
            sys.exit("Fix:\n" + "\n".join(f"- {error}" for error in errors))
        print("No separation problems found in the configuration.")
        return
    if low(args.version) in ("latest", "main", "master", "head", ""):
        sys.exit("Give an exact version, such as a commit, so that the same code moves through every environment.")
    env, errors = can_deploy(envs, args.env, args.version)
    if args.action == "can-deploy":
        if errors:
            sys.exit(f"Not ready for {env['name']}:\n" + "\n".join(f"- {error}" for error in errors))
        print(f"{args.version} may go to {env['name']}." + (" It needs explicit approval." if env["approval"] else ""))
        return
    LOG.parent.mkdir(exist_ok=True)
    releases()
    new = not LOG.exists()
    with LOG.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        if new:
            writer.writerow(HEADER)
        writer.writerow(
            [
                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                env["name"],
                args.version,
                args.result,
                args.by,
                " ".join(args.note.split()),
            ]
        )
    print(f"Recorded: {args.version} {args.result} in {env['name']}.")
    for error in errors:
        print(f"Out of order: {error}.")


if __name__ == "__main__":
    main()
