"""Tests for environments, reconciliation, alerts and test plans."""

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from support import KIT, RUNNER


class EnvironmentTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / ".claude").mkdir()
        self.envs = [
            {
                "name": n,
                "database": f"DB_{n}",
                "source": "SRC_LIVE" if n == "prod" else "SRC_TEST",
                "identity": f"svc_{n}",
                "data": "real" if n == "prod" else "masked",
                "approval": n == "prod",
                "production": n == "prod",
            }
            for n in ("dev", "qa", "uat", "prod")
        ]
        self.guard = {"read_only": ["SRC_TEST", "SRC_LIVE"], "production": ["prod", "DB_prod"]}

    def run_it(self, *args):
        (self.root / ".claude/environments.json").write_text(json.dumps(self.envs))
        (self.root / ".claude/data-guard.json").write_text(json.dumps(self.guard))
        result = subprocess.run(
            [sys.executable, str(KIT / "skills/manage-environments/scripts/environments.py"), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertNotIn("Traceback", result.stderr)
        return result.returncode, result.stdout + result.stderr

    def test_check(self):
        code, out = self.run_it("check")
        self.assertEqual(code, 0, out)
        self.assertIn("dev > qa > uat > prod", out)
        self.envs[1].update(database="db_DEV", source="SRC_LIVE", data="real")
        self.envs[3].update(approval=False, identity="svc_uat")
        self.guard = {"read_only": ["SRC_TEST"], "production": ["prod"]}
        code, out = self.run_it("check")
        self.assertEqual(code, 1)
        for text in (
            "dev and qa share the database",
            "uat and prod share the identity",
            "qa reads the live source",
            "qa holds real data",
            "must need approval",
            "add the source SRC_LIVE",
            "add DB_prod to production",
        ):
            self.assertIn(text, out)

    def test_promotion(self):
        def record(env, result="passed"):
            return self.run_it("record", "--env", env, "--version", "abc1", "--result", result, "--by", "CI")

        self.assertEqual(self.run_it("can-deploy", "--env", "dev", "--version", "abc1")[0], 0)
        self.assertIn("never released to dev", self.run_it("can-deploy", "--env", "qa", "--version", "abc1")[1])
        record("dev")
        self.assertEqual(self.run_it("can-deploy", "--env", "QA", "--version", "abc1")[0], 0)
        self.assertEqual(self.run_it("can-deploy", "--env", "qa", "--version", "other")[0], 1)
        record("qa")
        record("uat", "failed")
        self.assertIn("is 'failed'", self.run_it("can-deploy", "--env", "prod", "--version", "abc1")[1])
        record("uat")
        code, out = self.run_it("can-deploy", "--env", "prod", "--version", "abc1")
        self.assertEqual(code, 0)
        self.assertIn("explicit approval", out)
        self.assertEqual(self.run_it("can-deploy", "--env", "prod", "--version", "latest")[0], 1)
        self.assertEqual(self.run_it("can-deploy", "--env", "moon", "--version", "abc1")[0], 1)


class ReconcileTest(unittest.TestCase):
    SCRIPT = KIT / "skills/reconcile/scripts/reconcile.py"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def run_script(self, *args):
        return subprocess.run(
            [sys.executable, str(self.SCRIPT), *map(str, args)], capture_output=True, text=True, cwd=self.folder
        )

    def query(self, *args):
        """Generate the SQL, check that the query tool accepts it, and run it."""
        made = self.run_script("sql", args[0], "--a", "src", "--b", "tgt", *args[1:])
        self.assertEqual(made.returncode, 0, made.stderr)
        checked = subprocess.run(
            [sys.executable, str(RUNNER), "--engine", "psql", "--dry-run", made.stdout], capture_output=True, text=True
        )
        self.assertEqual(checked.returncode, 0, checked.stderr + made.stdout)
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("""create table src (id, day, amount, status); create table tgt (order_id, day, amount, status);
            insert into src values (1,'d1',10,'x'), (2,'d1',20,'x'), (3,'d2',30,null), (4,'d2',40,'x'), (5,'d3',5,'x'), (null,'d3',1,'x');
            insert into tgt values (1,'d1',20,'x'), (2,'d1',10,'x'), (3,'d2',30.004,'y'), (4,'d2',40,'x'), (4,'d2',40,'x'), (9,'d3',5,'x');""")
        return db.execute(made.stdout).fetchall()

    def test_totals(self):
        self.assertEqual(
            self.query("totals", "--sum", "amount", "--slice", "day", "--where", "day < 'd3'"),
            [("d1", 2, 2, 0, 30, 30, 0), ("d2", 2, 3, -1, 70, 110.004, 70 - 110.004)],
        )
        self.assertEqual(self.query("totals"), [(6, 6, 0)])
        self.assertEqual(self.query("totals", "--where-a", "id = 1", "--where-b", "day = 'none'"), [(1, 0, 1)])

    def test_keys(self):
        self.assertEqual(
            dict(self.query("keys", "--key", "id:order_id")),
            {
                "keys only in a": 2,
                "keys only in b": 1,
                "repeated keys in a": 0,
                "repeated keys in b": 1,
                "rows with an empty key in a": 1,
                "rows with an empty key in b": 0,
            },
        )
        self.assertEqual(
            set(self.query("rows", "--key", "id:order_id")), {("only in a", 5), ("only in a", None), ("only in b", 9)}
        )

    def test_values(self):
        base = ("values", "--key", "id:order_id", "--compare", "amount,status")
        self.assertEqual(self.query(*base), [(5, 3, 1)])
        self.assertEqual(self.query(*base, "--tolerance", "amount=0.01"), [(5, 2, 1)])
        self.assertEqual(self.query(*base, "--tolerance", "amount=100%"), [(5, 0, 1)])

    def test_bad_input(self):
        self.assertNotEqual(
            self.run_script("sql", "keys", "--a", "x; drop table y", "--b", "z", "--key", "id").returncode, 0
        )
        self.assertNotEqual(self.run_script("sql", "keys", "--a", "x", "--b", "z", "--key", "id)").returncode, 0)
        self.assertNotEqual(self.run_script("sql", "keys", "--a", "x", "--b", "z").returncode, 0)

    def compare(self, a, b, *args):
        Path(self.folder, "a.csv").write_text(a)
        Path(self.folder, "b.csv").write_text(b)
        return self.run_script("compare", "a.csv", "b.csv", "--key", "day", *args)

    def test_compare(self):
        log = ("--name", "orders", "--log", "logs/r.csv")
        a = "day,n,city\nd1,10,Oslo\nd2,20,Rome\n"
        self.assertIn("Verdict: PASS", self.compare(a, "day,n,city\nd2,20.00,Rome\nd1,10,Oslo\n", *log).stdout)
        swapped = self.compare(a, "day,n,city\nd1,20,Oslo\nd2,10,Secret\n", *log)
        self.assertEqual(swapped.returncode, 1)
        self.assertIn("cancel out", swapped.stdout)
        self.assertNotIn("Secret", swapped.stdout)
        self.assertIn("Only in b: 1, such as d3", self.compare(a, a + "d3,1,Bonn\n").stdout)
        empty = self.compare("day,n\n", "day,n\n", *log)
        self.assertEqual((empty.returncode, "NOT CHECKED" in empty.stdout), (2, True))
        lines = Path(self.folder, "logs/r.csv").read_text().splitlines()
        self.assertEqual([line.split(",")[-1] for line in lines], ["verdict", "PASS", "FAIL", "NOT CHECKED"])

    def test_compare_tolerance_and_columns(self):
        a, b = "day,n\nd1,100\n", "day,total\nd1,101\n"
        self.assertIn("line up", self.compare(a, b).stderr)
        self.assertEqual(self.compare(a, b, "--rename", "n:total", "--tolerance", "n=1").returncode, 0)
        self.assertEqual(self.compare(a, b, "--rename", "n:total", "--tolerance", "n=0.5%").returncode, 1)
        self.assertIn("more than once", self.compare("day,n\nd1,1\nd1,2\n", "day,n\nd1,3\n").stderr)


class AlertsTest(unittest.TestCase):
    FOLDER = KIT / "skills/set-up-alerts"

    def run_script(self, *args):
        return subprocess.run(
            [sys.executable, str(self.FOLDER / "scripts/alerts.py"), *map(str, args)], capture_output=True, text=True
        )

    def test_check(self):
        template = self.FOLDER / "alerts.template.csv"
        good = self.run_script("check", template, "--pipelines", "orders_daily")
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn("never tested", good.stdout)
        self.assertIn(
            "stock: no alert when it never starts", self.run_script("check", template, "--pipelines", "stock").stderr
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "a.csv")
            path.write_text(
                template.read_text().splitlines()[0] + "\np,failure,Any,urgent,jo@x.org,https://hook/1,,,2026-01-01\n"
            )
            bad = self.run_script("check", path, "--today", "2026-12-31")
        for part in ("needs runbook", "needs respond_within", "secret webhook", "a role", "never starts"):
            self.assertIn(part, bad.stderr)
        self.assertNotIn("https://hook", bad.stdout + bad.stderr)
        self.assertIn("364 days ago", bad.stdout)

    def test_threshold(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "h.csv")
            start = date(2026, 1, 5)
            days = [start + timedelta(days=i) for i in range(84)]
            rows = [(d, 100 if d.weekday() > 4 else 1000 + i % 7 * 10) for i, d in enumerate(days)]
            rows[30] = (rows[30][0], 0)
            path.write_text("date,rows\n" + "".join(f"{d},{n}\n" for d, n in rows))
            out = self.run_script("threshold", path, "--column", "rows", "--by-weekday").stdout
            self.assertIn(f"- {rows[30][0]}: 0", out)
            self.assertEqual(out.count("\n- "), 1, out)
            self.assertIn("| Sat | 12 | 100 | 95 | 105 | 0 |", out)
            self.assertIn("Too few runs", self.run_script("threshold", path, "--column", "rows", "--days", "5").stdout)


class TestPlanTest(unittest.TestCase):
    SCRIPT = KIT / "skills/test-pipeline/scripts/test_plan.py"

    def run_script(self, *args):
        return subprocess.run([sys.executable, str(self.SCRIPT), *map(str, args)], capture_output=True, text=True)

    def test_plan(self):
        made = self.run_script("new", "--traits", "incremental,files")
        self.assertIn("late-rows,", made.stdout)
        self.assertNotIn("stream-", made.stdout)
        self.assertEqual(self.run_script("new", "--traits", "nope").returncode, 1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "p.csv")

            def check(text, stage="qa", version="v2"):
                path.write_text(text)
                return self.run_script("check", path, "--for", stage, "--version", version)

            self.assertIn("rerun: not run yet", check(made.stdout).stderr)
            done = "".join(
                line.replace(",planned,,", ",passed,run 7,v2") if ",qa," in line else line
                for line in made.stdout.splitlines(True)
            )
            good = check(done)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertIn("later environment: downstream", good.stdout)
            self.assertIn("peak: not run yet", check(done, "prod").stderr)
            self.assertIn("rerun: passed on version v2, not v3", check(done, version="v3").stderr)
            self.assertIn("passed without evidence", check(done.replace("run 7", "", 1)).stderr)
            self.assertIn("requires a reason", check(done.replace("passed,run 7", "not needed,", 1)).stderr)
            self.assertIn(
                "rollback: failed",
                check(
                    "".join(
                        line.replace("planned", "failed") if line.startswith("rollback") else line
                        for line in done.splitlines(True)
                    )
                ).stderr,
            )
            self.assertIn(
                "rerun: missing",
                check("".join(line for line in done.splitlines(True) if not line.startswith("rerun"))).stderr,
            )
