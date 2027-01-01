"""Tests for requirements, mapping, volume and lineage."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import KIT


class RequirementsTest(unittest.TestCase):
    FOLDER = KIT / "skills/gather-requirements"

    def check(self, text, stage):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "r.md")
            path.write_text(text)
            result = subprocess.run(
                [sys.executable, str(self.FOLDER / "scripts/check_requirements.py"), str(path), "--stage", stage],
                capture_output=True,
                text=True,
            )
            self.assertNotIn("Traceback", result.stderr)
            return result.returncode, result.stdout + result.stderr

    def test_stages(self):
        blank = (self.FOLDER / "requirements.template.md").read_text()
        code, out = self.check(blank, "design")
        self.assertEqual(code, 1)
        self.assertIn("B1 (open)", out)
        self.assertNotIn("O4", out)
        design = re.sub(r"(\| design!? \|)  \| open \|", r"\1 yes | confirmed |", blank)
        self.assertEqual(self.check(design, "design")[0], 0)
        self.assertIn("Q1 (open)", self.check(design, "build")[1])
        full = blank.replace("|  | open |", "| a \\| b | confirmed |")
        self.assertEqual(self.check(full, "production")[0], 0, self.check(full, "production")[1])

    def test_mistakes(self):
        full = (self.FOLDER / "requirements.template.md").read_text().replace("|  | open |", "| yes | confirmed |")
        lines = full.splitlines()

        def edit(name, old, new):
            return "\n".join(line.replace(old, new) if line.startswith(f"| {name} |") else line for line in lines)

        for text, expected in [
            (edit("P1", "confirmed", "assumed"), "P1 (critical"),
            (edit("B2", "| yes |", "|  |"), "B2 (marked confirmed"),
            (edit("P1", "design!", "production"), "P1: 'Needed by' was changed"),
            ("\n".join(x for x in lines if not x.startswith("| P3 |")), "P3: removed"),
            (edit("B3", "yes", "a | b"), "B3: expected 6 cells"),
        ]:
            with self.subTest(expected=expected):
                code, out = self.check(text, "design")
                self.assertEqual(code, 1)
                self.assertIn(expected, out)
        code, out = self.check(edit("B2", "confirmed", "assumed"), "design")
        self.assertEqual(code, 0)
        self.assertIn("Assumed B2", out)


class MappingTest(unittest.TestCase):
    HEADER = "target_column,target_type,source_table,source_column,source_type,rule_type,transformation,empty_handling,status\n"

    def check(self, rows, *args):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "m.csv")
            path.write_text(self.HEADER + rows)
            result = subprocess.run(
                [sys.executable, str(KIT / "skills/map-source-to-target/scripts/check_mapping.py"), str(path), *args],
                capture_output=True,
                text=True,
            )
            self.assertNotIn("Traceback", result.stderr)
            return result.returncode, result.stdout + result.stderr

    def test_good(self):
        code, out = self.check(
            "order_id,int,raw.o,id,int,direct,,reject,confirmed\n"
            'total,decimal,raw.o,qty;price,int,derive,"round(qty * price, 2)",null,assumed\n'
            "loaded_at,timestamp,,,,generated,load time,,confirmed\n",
            "--source",
            "raw.o=id,qty,price,note",
            "--target",
            "order_id,total,loaded_at",
        )
        self.assertEqual(code, 0, out)
        self.assertIn("confirm: total", out)
        self.assertIn("not used: raw.o.note", out)

    def test_bad(self):
        code, out = self.check(
            "a,int,raw.o,id,text,direct,,reject,confirmed\na,int,raw.o,gone,int,derive,,,maybe\n"
            "z,int,raw.x,id,int,direct,,null,confirmed\n",
            "--source",
            "raw.o=id",
            "--target",
            "a,b",
        )
        self.assertEqual(code, 1)
        for text in (
            "mapped 2 times",
            "use 'convert'",
            "needs a transformation",
            "no column 'gone'",
            "status must be",
            "empty values",
            "raw.x wasn't given",
            "b: target column isn't mapped",
            "z: not a column",
        ):
            self.assertIn(text, out)
        self.assertEqual(self.check("a,int\n")[0], 1)


class VolumeTest(unittest.TestCase):
    def estimate(self, *args):
        return subprocess.run(
            [sys.executable, str(KIT / "skills/data-engineer/scripts/estimate_volume.py"), *args],
            capture_output=True,
            text=True,
        )

    def test_numbers(self):
        out = self.estimate(
            "--rows-per-day",
            "1000000",
            "--row-bytes",
            "1000",
            "--history-days",
            "100",
            "--growth",
            "0",
            "--peak",
            "2",
            "--window-minutes",
            "100",
            "--rate-mb",
            "1",
        ).stdout
        self.assertIn("| Start | 1,000,000 | 1.0 GB | 100,000,000 | 25.0 GB |", out)
        self.assertIn("| 1 year | 1,000,000 | 1.0 GB | 465,000,000 | 116.2 GB |", out)
        self.assertIn("needs 0.33 MB/s", out)
        self.assertIn("takes 33 minutes: fits", out)
        self.assertIn("Initial history: 27.8 hours", out)
        self.assertIn("by day", out)

    def test_limits(self):
        small = self.estimate(
            "--rows-per-day", "1000", "--row-bytes", "100", "--retention-days", "30", "--growth", "100"
        ).stdout
        self.assertIn("none needed", small)
        self.assertIn("| Start | 1,000 | 100.0 KB | 0 |", small)
        kept = self.estimate(
            "--rows-per-day", "1000", "--row-bytes", "100", "--retention-days", "30", "--history-days", "90"
        ).stdout
        self.assertEqual(kept.count("| 30,000 |"), 3)
        slow = self.estimate("--rows-per-day", "1e9", "--row-bytes", "1000", "--rate-mb", "5").stdout
        self.assertIn("DOES NOT FIT", slow)
        self.assertIn("NEVER catch up", slow)
        self.assertNotEqual(self.estimate("--rows-per-day", "0", "--row-bytes", "1").returncode, 0)


class LineageTest(unittest.TestCase):
    def test_lineage(self):
        files = {
            "models/stg_orders.sql": "select id, status from {{ source('shop', 'orders') }}",
            "models/fct_orders.sql": "-- from ghost\nwith s as (select * from {{ ref('stg_orders') }}),\nc as (select 1 from raw.customers)\nselect status from s join c",
            "etl/load.sql": "insert into mart.daily\nselect extract(day from ts) as d from analytics.fct_orders",
            "etl/job.py": "df = spark.table('mart.daily')\ndf.write.saveAsTable('ml.features')\n",
            "models/schema.yml": "models:\n  - name: fct_orders\n",
        }
        with tempfile.TemporaryDirectory() as folder:
            for name, text in files.items():
                path = Path(folder, name)
                path.parent.mkdir(exist_ok=True)
                path.write_text(text)

            def run(*args):
                return subprocess.run(
                    [sys.executable, str(KIT / "skills/impact-analysis/scripts/lineage.py"), *args],
                    cwd=folder,
                    capture_output=True,
                    text=True,
                )

            out = run("FCT_ORDERS", "--column", "status").stdout
            for part in (
                "| 1 | stg_orders | fct_orders | models/fct_orders.sql:2 |",
                "| 1 | customers |",
                "| 2 | orders | stg_orders |",
                "| 1 | daily | fct_orders | etl/load.sql:2 |",
                "| 2 | features | daily | etl/job.py:1 |",
                "models/fct_orders.sql:4: select status",
                "SELECT * hides",
                "- models/schema.yml",
            ):
                self.assertIn(part, out)
            self.assertNotIn("ghost", out)
            self.assertNotIn("| s |", out)
            self.assertEqual(run("nope").returncode, 1)
            self.assertIn(
                "| daily | etl/load.sql | fct_orders |", run("--all").stdout.replace("fct_orders, ts", "fct_orders")
            )
