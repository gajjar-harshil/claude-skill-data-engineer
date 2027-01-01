"""Tests for the safety and session hooks."""

import json
import tempfile
import unittest
from pathlib import Path

from support import hook


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name)
        (self.project / ".claude").mkdir()
        (self.project / ".claude/data-guard.json").write_text('{"read_only": ["SRC_DB"], "production": ["LIVE"]}')
        (self.project / "bad.sql").write_text("-- tidy up\ndrop table a.b;")
        (self.project / "good.sql").write_text("-- we never drop table here\nselect 1;")

    def decision(self, tool, data):
        out = hook("guard.py", {"tool_name": tool, "tool_input": data, "cwd": str(self.project)}, self.project)
        return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else None

    def check(self, expected, commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(self.decision("Bash", {"command": command}), expected)

    def test_asks(self):
        self.check(
            "ask",
            [
                'psql -c "DROP TABLE x"',
                'psql -c "truncate orders"',
                "psql -f bad.sql",
                "psql < bad.sql",
                'bq query "delete from a.b where 1=1"',
                'snow sql -q "update a.b set c = 1"',
                'snow sql -q "merge into t using s on t.a=s.a when matched then update set b=1"',
                "dbt run --full-refresh",
                "dbt run --target prod",
                "dbt build --target LIVE",
                "snow dbt deploy p",
                "airflow dags backfill d",
                "aws s3 rm s3://b/k",
                "terraform destroy",
                "bq rm a.b",
                "kubectl delete pod x",
            ],
        )

    def test_denies(self):
        self.check(
            "deny",
            [
                'snow sql -q "insert into SRC_DB.a.b select 1"',
                'snow sql -q "create or replace table src_db.a.b as select 1"',
                'snow sql -q "drop table if exists SRC_DB.a.b"',
                "cat ~/.dbt/profiles.yml",
                "cat .env",
                "head .env.local",
                "base64 ~/keys/key.p8",
                "snow dbt deploy p --force",
            ],
        )

    def test_allows(self):
        self.check(
            None,
            [
                'psql -c "select * from orders limit 5"',
                "psql -f good.sql",
                'snow sql -q "select * from SRC_DB.a.b"',
                'snow sql -q "create table dev.a.b as select * from SRC_DB.a.b"',
                "dbt test --target dev",
                "dbt build --target dev",
                'grep -ri "drop table" .',
                'git commit -m "drop table docs"',
                "truncate -s 0 f.log",
                "terraform plan",
                "aws s3 ls",
                "cat .env.example",
                "ls ~/.dbt",
                "pytest",
                "cat bad.sql",
                "cat .envrc.md",
            ],
        )

    def test_other_tools(self):
        self.assertEqual(self.decision("Read", {"file_path": "/h/.dbt/profiles.yml"}), "deny")
        self.assertIsNone(self.decision("Read", {"file_path": "/p/models/a.sql"}))
        self.assertEqual(self.decision("Write", {"file_path": "a.py", "content": "k = 'AKIA" + "A" * 16 + "'"}), "deny")
        self.assertEqual(
            self.decision("Write", {"file_path": "a.py", "content": "db_password = 'hunter2hunter2'"}), "ask"
        )
        self.assertIsNone(
            self.decision("Write", {"file_path": "a.py", "content": "password = os.environ['DB_PASSWORD']"})
        )
        self.assertEqual(self.decision("mcp__db__run", {"sql": "delete from a"}), "ask")
        self.assertIsNone(self.decision("mcp__docs__write", {"content": "how to drop table safely"}))

    def test_broken_config_asks(self):
        (self.project / ".claude/data-guard.json").write_text("{")
        self.assertEqual(self.decision("Bash", {"command": "ls"}), "ask")


class OtherHooksTest(unittest.TestCase):
    def test_check_file(self):
        cases = {
            "a.py": ("def f(:", True),
            "b.py": ("x = 1\n", False),
            "c.json": ("{,}", True),
            "d.yml": ("a: [1", True),
            "e.yml": ("a: \"{{ ref('x') }}\"\n", False),
            "f.sql": ("<<<<<<< HEAD\n", True),
            "g.sql": ("select 1", False),
        }
        with tempfile.TemporaryDirectory() as folder:
            for name, (text, bad) in cases.items():
                with self.subTest(name=name):
                    path = Path(folder, name)
                    path.write_text(text)
                    self.assertEqual(bool(hook("check_file.py", {"tool_input": {"file_path": str(path)}}, folder)), bad)

    def test_detect_stack(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(hook("detect_stack.py", {}, folder), "")
            Path(folder, "dbt_project.yml").write_text("name: x")
            Path(folder, "requirements.txt").write_text("apache-airflow==2.9\ndbt_snowflake\n")
            out = hook("detect_stack.py", {}, folder)
            for word in ("dbt (", "Airflow", "dbt on Snowflake", "/setup-project"):
                self.assertIn(word, out)
