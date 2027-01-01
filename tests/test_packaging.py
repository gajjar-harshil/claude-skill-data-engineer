"""Tests for the installer, plugin and file formats."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import KIT, ROOT


class InstallTest(unittest.TestCase):
    def run_install(self, *args, home=None):
        env = {**os.environ, **({"HOME": str(home)} if home else {})}
        return subprocess.run(
            [sys.executable, str(ROOT / "install.py"), *map(str, args)],
            capture_output=True,
            text=True,
            env=env,
            check=True,
        ).stdout

    def test_project(self):
        with tempfile.TemporaryDirectory() as folder:
            claude = Path(folder, ".claude")
            (claude / "agents").mkdir(parents=True)
            (claude / "agents/data-reviewer.md").write_text("mine")
            (claude / "settings.json").write_text('{"model": "x", "permissions": {"deny": ["Read(./a)"]}}')
            self.assertIn("SKIPPED", self.run_install(folder))
            self.run_install(folder)
            self.assertEqual((claude / "agents/data-reviewer.md").read_text(), "mine")
            settings = json.loads((claude / "settings.json").read_text())
            self.assertEqual(settings["model"], "x")
            self.assertIn("Read(./a)", settings["permissions"]["deny"])
            self.assertEqual(len(settings["hooks"]["PreToolUse"]), 1)
            self.run_install(folder, "--update")
            self.assertEqual((claude / "agents/data-reviewer.md.bak").read_text(), "mine")
            (claude / "agents/data-reviewer.md").write_text("mine again")
            self.run_install(folder, "--update")
            self.assertEqual((claude / "agents/data-reviewer.md.bak").read_text(), "mine")
            self.assertEqual((claude / "agents/data-reviewer.md.bak2").read_text(), "mine again")

    def test_global(self):
        with tempfile.TemporaryDirectory() as home:
            self.run_install("--global", home=home)
            settings = json.loads(Path(home, ".claude/settings.json").read_text())
            command = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
            script = command.split('"')[1]
            self.assertTrue(Path(script).is_file(), command)


class PluginTest(unittest.TestCase):
    def setUp(self):
        self.plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())

    def test_lists_everything(self):
        self.assertEqual(self.plugin["skills"], ["./.claude/skills/"])
        self.assertEqual(
            sorted(self.plugin["agents"]), sorted(f"./.claude/agents/{p.name}" for p in KIT.glob("agents/*.md"))
        )

    def test_hooks_match_settings(self):
        settings = (KIT / "settings.json").read_text().replace("$CLAUDE_PROJECT_DIR", "${CLAUDE_PLUGIN_ROOT}")
        self.assertEqual(self.plugin["hooks"], json.loads(settings)["hooks"])

    def test_version_matches_changelog(self):
        latest = re.search(r"(?m)^## (\d+\.\d+\.\d+) - \d{4}-\d{2}-\d{2}$", (ROOT / "CHANGELOG.md").read_text())
        self.assertEqual(self.plugin["version"], latest[1])

    def test_marketplace(self):
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual([(p["name"], p["source"]) for p in market["plugins"]], [(self.plugin["name"], "./")])


class FormatTest(unittest.TestCase):
    def test_frontmatter_and_links(self):
        import yaml

        skills = {p.parent.name: p for p in KIT.glob("skills/*/SKILL.md")}
        agents = {p.stem: p for p in KIT.glob("agents/*.md")}
        for name, path in [*skills.items(), *agents.items()]:
            with self.subTest(name=name):
                text = path.read_text()
                meta = yaml.safe_load(text.split("---\n")[1])
                self.assertEqual(meta["name"], name)
                self.assertTrue(20 < len(meta["description"]) < 600)
                for skill in meta.get("skills", []):
                    self.assertIn(skill, skills)
                for link in re.findall(r"\]\(([^)#]+)\)", text):
                    self.assertTrue((path.parent / link).exists(), link)
                for agent in re.findall(r"`([a-z-]+)` agent", text):
                    self.assertIn(agent, agents)
                for skill in re.findall(r"`/?([a-z-]+)` skill", text):
                    self.assertIn(skill, skills)
