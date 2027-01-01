"""Paths and helpers shared by the tests."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / ".claude"
RUNNER = KIT / "skills/query-data/scripts/run_query.py"


def hook(name, event, project):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    result = subprocess.run(
        [sys.executable, str(KIT / "hooks" / name)], input=json.dumps(event), capture_output=True, text=True, env=env
    )
    assert result.returncode == 0, result.stderr
    return result.stdout
