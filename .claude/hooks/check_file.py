#!/usr/bin/env python3
"""PostToolUse hook: report syntax errors in a file straight after Claude edits it."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


def problem_in(path):
    text = path.read_text(errors="ignore")
    if re.search(r"(?m)^(<{7} |>{7} )", text):
        return "unresolved merge conflict markers"
    if path.suffix == ".py":
        try:
            compile(text, str(path), "exec", dont_inherit=True)
        except (SyntaxError, ValueError) as error:
            return f"Python syntax error: {error}"
        if shutil.which("ruff"):
            result = subprocess.run(
                [
                    "ruff",
                    "check",
                    "--quiet",
                    "--no-cache",
                    "--output-format",
                    "concise",
                    "--select",
                    "E9,F63,F7,F82",
                    str(path),
                ],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if result.returncode == 1:
                return result.stdout.strip()[:2000]
    elif path.suffix == ".json" and ".vscode" not in path.parts and not path.name.startswith("tsconfig"):
        try:
            json.loads(text)
        except ValueError as error:
            return f"invalid JSON: {error}"
    elif path.suffix in (".yml", ".yaml") and "{%" not in text and "templates" not in path.parts:
        try:
            import yaml
        except ImportError:
            return None
        try:
            list(yaml.compose_all(text, Loader=yaml.SafeLoader))
        except yaml.YAMLError as error:
            return f"invalid YAML: {error}"
    return None


def main():
    name = json.load(sys.stdin).get("tool_input", {}).get("file_path", "")
    path = Path(name)
    if name and path.is_file() and path.stat().st_size < 1_000_000:
        problem = problem_in(path)
        if problem:
            print(json.dumps({"decision": "block", "reason": f"{path.name}: {problem}"}))


if __name__ == "__main__":
    main()
