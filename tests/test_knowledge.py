"""Tests for the knowledge base, changelog and reports."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import KIT, ROOT, hook


class KnowledgeTest(unittest.TestCase):
    SCRIPT = KIT / "skills/knowledge-base/scripts/kb.py"

    def kb(self, folder, *args, ok=True):
        result = subprocess.run([sys.executable, str(self.SCRIPT), *args], cwd=folder, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout + result.stderr

    def add(self, folder, title, *extra, scope="project", ok=True):
        return self.kb(
            folder,
            "add",
            "--kind",
            "use-case",
            "--title",
            title,
            "--subject",
            "sales.return_qty",
            "--applies-to",
            scope,
            "--here",
            f"{title}: details",
            "--source",
            "user",
            *extra,
            ok=ok,
        )

    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder:
            index = Path(folder, "knowledge/INDEX.md")
            self.add(folder, "Returns are ignored")
            self.assertIn("check for a conflict", self.add(folder, "Returns count as demand", scope="spare parts"))
            self.assertIn("already exists", self.add(folder, "Returns are ignored", ok=False))
            self.add(folder, "Returns are subtracted", "--replaces", "returns-are-ignored")
            text = index.read_text()
            self.assertIn("applies to: spare parts", text)
            self.assertIn("Returns are subtracted", text)
            self.assertNotIn("Returns are ignored", text)
            self.assertIn("[REPLACED]", self.kb(folder, "find", "ignored"))
            self.assertIn("No entry", self.add(folder, "Other", "--replaces", "nope", ok=False))
            self.assertFalse(Path(folder, "knowledge/other.md").exists())
            self.assertIn("Nothing looks outdated", self.kb(folder, "check"))
            self.add(folder, "Old guess", "--status", "assumed", "--why", "see `src/gone.sql`")
            old = Path(folder, "knowledge/old-guess.md")
            old.write_text(re.sub("date: .*", "date: 2020-01-01", old.read_text()))
            out = self.kb(folder, "check")
            self.assertIn("still assumed", out)
            self.assertIn("src/gone.sql, which doesn't exist", out)
            Path(folder, "knowledge/broken.md").write_text("hello")
            self.assertIn("broken.md", self.kb(folder, "index", ok=False))

    def test_loaded_at_session_start(self):
        with tempfile.TemporaryDirectory() as folder:
            self.add(folder, "Returns count as demand", "--status", "assumed", scope="spare parts")
            out = hook("detect_stack.py", {}, folder)
            self.assertIn("Returns count as demand", out)
            self.assertIn("[ASSUMED]", out)
            for n in range(60):
                self.add(folder, f"Fact number {n} " + "long words " * 15)
            out = hook("detect_stack.py", {}, folder)
            self.assertIn("more in knowledge/INDEX.md", out)
            self.assertLess(len(out), 8000)


class ChangelogTest(unittest.TestCase):
    def test_changelog(self):
        scripts = KIT / "skills/knowledge-base/scripts"
        with tempfile.TemporaryDirectory() as folder:

            def run(name, *args):
                return subprocess.run(
                    [sys.executable, str(scripts / name), *args], cwd=folder, capture_output=True, text=True
                )

            def add(title, *args, objects="mart.sales"):
                return run(
                    "changelog.py",
                    "add",
                    "--pipeline",
                    "daily, " + objects[5:],
                    "--type",
                    "changed",
                    "--title",
                    title,
                    "--objects",
                    objects,
                    "--what",
                    "a to b",
                    "--why",
                    "asked",
                    "--numbers",
                    "none",
                    "--approved-by",
                    "owner",
                    *args,
                )

            self.assertEqual(run("changelog.py", "check").returncode, 1)
            self.assertEqual(add("First").returncode, 0)
            self.assertEqual(add("Second", "--breaking", "--users-must", "use v2", objects="mart.stock").returncode, 0)
            self.assertIn("exists", add("First").stderr)
            self.assertIn("what users must do", add("Third", "--breaking").stderr)
            path = Path(folder, "knowledge/changelog.md")
            text = path.read_text()
            self.assertLess(text.index("Second"), text.index("First"))
            self.assertNotIn("Third", text)
            listed = run("changelog.py", "list", "--object", "stock").stdout
            self.assertIn("Second [BREAKING]", listed)
            self.assertNotIn("First", listed)
            self.assertIn("Second", run("changelog.py", "list", "--pipeline", "stock").stdout)
            self.assertNotIn("First", run("changelog.py", "list", "--pipeline", "stock").stdout)
            self.assertEqual(run("changelog.py", "list", "--pipeline", "sto").stdout, "Nothing found.\n")
            self.assertEqual(run("changelog.py", "release", "--version", "abc", "--title", "First").returncode, 0)
            waiting = run("changelog.py", "list", "--unreleased").stdout
            self.assertIn("Second", waiting)
            self.assertNotIn("First", waiting)
            self.assertEqual(run("changelog.py", "release", "--version", "x", "--title", "Nope").returncode, 1)
            self.assertEqual(run("changelog.py", "check").returncode, 0)
            self.assertEqual(run("kb.py", "index").returncode, 0, "the changelog isn't a knowledge entry")
            self.assertIn("(changelog.md)", Path(folder, "knowledge/INDEX.md").read_text())
            path.write_text(path.read_text().replace("- **Why:** asked", "- **Why:**", 1))
            self.assertIn("Why is empty", run("changelog.py", "check").stderr)

    def test_toolkit_changelog(self):
        text, readme = (ROOT / "CHANGELOG.md").read_text(), (ROOT / "README.md").read_text()
        for name in [p.parent.name for p in KIT.glob("skills/*/SKILL.md")] + [p.stem for p in KIT.glob("agents/*.md")]:
            self.assertIn(f"`{name}`", text, "add it to CHANGELOG.md")
            self.assertRegex(readme, rf"(?m)^\| `/?{name}` \|", "list it in README.md")


class ReportTest(unittest.TestCase):
    SCRIPT = KIT / "skills/share-report/scripts/report.py"

    def run_it(self, folder, *args, ok=True):
        result = subprocess.run([sys.executable, str(self.SCRIPT), *args], cwd=folder, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr)

    def test_page(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "a.md").write_text(
                "# Orders <b>\n\nText with **bold**, `a < b` and [x](javascript:alert(1)) [y](https://e.org).\n\n"
                "## One\n| T | S |\n| --- | --- |\n| a \\| b | STOP |\n\n- p\n- q\n\n<script>x</script>\n\n```\n<i>\n```\n"
            )
            self.run_it(folder, "page", "a.md", "--out", "out/a.html")
            text = Path(folder, "out/a.html").read_text()
            for part in (
                "Orders &lt;b&gt;",
                "<strong>bold</strong>",
                "<code>a &lt; b</code>",
                'href="https://e.org"',
                "<td>a | b</td>",
                '<span class="bad">STOP</span>',
                "<li>p</li><li>q</li>",
                "&lt;script&gt;",
                "<pre><code>&lt;i&gt;",
            ):
                self.assertIn(part, text)
            self.assertNotIn("javascript:", text)

    def test_site(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "knowledge/mappings").mkdir(parents=True)
            (root / "knowledge/INDEX.md").write_text("# Index\n- [m](mappings/m.csv)\n")
            (root / "knowledge/mappings/m.csv").write_text("a,b\n1,2\n")
            self.run_it(folder, "site")
            self.run_it(folder, "site")
            self.assertIn('href="mappings/m.csv.html"', (root / "data-docs/knowledge/INDEX.md.html").read_text())
            self.assertIn("../../index.html", (root / "data-docs/knowledge/mappings/m.csv.html").read_text())
            self.run_it(folder, "site", "--out", "knowledge", ok=False)
