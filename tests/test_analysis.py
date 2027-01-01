"""Tests for experiments and model evaluation."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import KIT


class ExperimentTest(unittest.TestCase):
    def run_script(self, *args):
        return subprocess.run(
            [sys.executable, str(KIT / "skills/run-experiment/scripts/experiment.py"), *args],
            capture_output=True,
            text=True,
        )

    def test_size(self):
        # (1.95996 + 0.84162)^2 * (0.10*0.90 + 0.11*0.89) / 0.01^2 = 14748.3...; means: 2 * 7.8489 * (40/5)^2 = 1004.7
        out = self.run_script("size", "--baseline", "0.10", "--change", "0.01", "--per-day", "2000").stdout
        self.assertRegex(out, r"^14,7(48|49|50|51) cases")
        self.assertIn("Round up to whole weeks: 3", out)
        self.assertTrue(self.run_script("size", "--spread", "40", "--change", "5").stdout.startswith("1,005 cases"))
        self.assertNotEqual(self.run_script("size", "--baseline", "0.10", "--change", "10").returncode, 0)

    def test_compare(self):
        out = self.run_script("compare", "--a", "1000/10000", "--b", "1100/10000").stdout
        # pooled error = sqrt(0.105*0.895*2/10000) = 0.0043354, z = 2.3066, p = 0.0211; range 0.01 +/- 1.96*0.0043337
        for part in ("+1.00 points (+10.0%)", "+0.15 points to +1.85 points", "p = 0.0211", "unusual by chance"):
            self.assertIn(part, out)
        self.assertIn(
            "doesn't prove the groups are equal",
            self.run_script("compare", "--a", "1000/10000", "--b", "1010/10000").stdout,
        )
        self.assertIn("p = 0.0", self.run_script("compare", "--a", "50,10,1000", "--b", "51,10,1000").stdout)
        self.assertIn(
            "assignment or tracking", self.run_script("compare", "--a", "1000/10000", "--b", "1100/11000").stderr
        )
        self.assertIn("Too few", self.run_script("compare", "--a", "3/50", "--b", "9/50").stderr)
        self.assertNotEqual(self.run_script("compare", "--a", "5/4", "--b", "1/4").returncode, 0)


class EvaluateTest(unittest.TestCase):
    def run_script(self, text, *args):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "p.csv")
            path.write_text(text)
            return subprocess.run(
                [sys.executable, str(KIT / "skills/build-model/scripts/evaluate.py"), str(path), *args],
                capture_output=True,
                text=True,
            )

    def test_number(self):
        text = "actual,predicted,naive,region\n10,12,14,n\n20,19,26,n\n30,30,24,s\n"
        good = self.run_script(text, "--kind", "number", "--baseline", "naive", "--group", "region")
        self.assertEqual(good.returncode, 0, good.stderr)
        for part in (
            "| average error | 1 | 5.333 |",
            "| error as share of actual | 0.05 | 0.2667 |",
            "| bias | 0.3333 | 1.333 |",
            "| s | 1 (few rows) | 0 |",
            "81.2% lower",
        ):
            self.assertIn(part, good.stdout)
        worse = self.run_script(
            text.replace("predicted,naive", "naive,predicted"), "--kind", "number", "--baseline", "naive"
        )
        self.assertEqual(worse.returncode, 1)
        self.assertIn("Use the simple method", worse.stderr)
        self.assertIn("Line 3", self.run_script("actual,predicted\n1,1\n2,\n", "--kind", "number").stderr)

    def test_yes_no(self):
        text = "actual,predicted,base\n0,0.1,0.5\n0,0.4,0.5\n1,0.35,0.5\n1,0.8,0.5\n"
        out = self.run_script(text, "--kind", "yes-no", "--baseline", "base").stdout
        # Of four yes-no pairs three are in the right order; Brier = (0.01 + 0.16 + 0.4225 + 0.04) / 4
        for part in (
            "| ranking (AUC) | 0.75 | 0.5 |",
            "| probability error (Brier) | 0.1581 | 0.25 |",
            "| cases found (recall) | 0.5 | 1 |",
            "| 80-90% | 1 |",
        ):
            self.assertIn(part, out)
        self.assertIn("0 or 1", self.run_script("actual,predicted\n2,0.5\n", "--kind", "yes-no").stderr)
