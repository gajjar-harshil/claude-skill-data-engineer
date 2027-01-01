#!/usr/bin/env python3
"""Install these skills, agents and hooks into a project, or for all projects.

    python3 install.py /path/to/project
    python3 install.py --global            # installs to ~/.claude
    python3 install.py /path/to/project --update

Existing files that differ are left alone unless --update is given, in which
case the old version is kept beside it as <name>.bak, .bak2 and so on. Settings are merged.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / ".claude"
VARIABLE = '"$CLAUDE_PROJECT_DIR/.claude/hooks/'


def backup(path):
    """Return a free backup name, so an update never replaces an earlier backup."""
    number = 1
    while True:
        result = path.with_name(f"{path.name}.bak{number if number > 1 else ''}")
        if not result.exists():
            return result
        number += 1


def merge_settings(target, is_global):
    new = json.loads((SOURCE / "settings.json").read_text())
    path = target / "settings.json"
    current = json.loads(path.read_text()) if path.exists() else {}
    before = json.dumps(current)
    deny = current.setdefault("permissions", {}).setdefault("deny", [])
    deny += [rule for rule in new["permissions"]["deny"] if rule not in deny]
    for event, groups in new["hooks"].items():
        existing = current.setdefault("hooks", {}).setdefault(event, [])
        known = {hook.get("command") for group in existing for hook in group.get("hooks", [])}
        for group in groups:
            for hook in group["hooks"]:
                if is_global:
                    hook["command"] = hook["command"].replace(VARIABLE, f'"{target}/hooks/')
            if not all(hook["command"] in known for hook in group["hooks"]):
                existing.append(group)
    if json.dumps(current) != before:
        if path.exists():
            shutil.copy2(path, backup(path))
        path.write_text(json.dumps(current, indent=2) + "\n")
        print("updated  settings.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project", nargs="?", type=Path)
    parser.add_argument("--global", dest="is_global", action="store_true")
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args()
    if bool(args.project) == args.is_global:
        parser.error("give a project folder or --global")
    if args.project and not args.project.is_dir():
        sys.exit(f"Not a folder: {args.project}")
    target = Path.home() / ".claude" if args.is_global else args.project.resolve() / ".claude"
    if target == SOURCE:
        sys.exit("That is this workspace; it is already set up.")

    target.mkdir(exist_ok=True)
    skipped = []
    for part in ("skills", "agents", "hooks"):
        for source in sorted((SOURCE / part).rglob("*")):
            if not source.is_file() or "__pycache__" in source.parts:
                continue
            relative = source.relative_to(SOURCE)
            destination = target / relative
            if destination.exists():
                if destination.read_bytes() == source.read_bytes():
                    continue
                if not args.update:
                    skipped.append(relative)
                    continue
                shutil.copy2(destination, backup(destination))
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            print(f"copied   {relative}")
    merge_settings(target, args.is_global)
    for relative in skipped:
        print(f"SKIPPED  {relative} (different version exists; use --update to replace it)")
    print(f"Done: {target}. Start a new session, then run /setup-project in each project.")


if __name__ == "__main__":
    main()
