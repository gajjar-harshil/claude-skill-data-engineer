"""Tests for querying and profiling data."""

import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import KIT, RUNNER


class QueryTest(unittest.TestCase):
    def allowed(self, sql, engine):
        return (
            subprocess.run(
                [sys.executable, str(RUNNER), "--engine", engine, "--dry-run", sql], capture_output=True
            ).returncode
            == 0
        )

    def test_allowed(self):
        for engine, sql in [
            ("psql", "select * from orders limit 5;"),
            ("psql", "with a as (select 1) select * from a -- delete\n"),
            ("snow", "show tables"),
            ("snow", "select 'drop table x; delete' as note, updated_at from t"),
            ("dbt", "select * from {{ ref('orders') }}"),
            ("bq", "select * from `p.d.t`"),
            ("psql", "explain select 1"),
        ]:
            with self.subTest(sql=sql):
                self.assertTrue(self.allowed(sql, engine))

    def test_refused(self):
        for engine, sql in [
            ("psql", "delete from a"),
            ("psql", "select 1; drop table a"),
            ("psql", "with d as (delete from a returning *) select * from d"),
            ("psql", "select * into b from a"),
            ("psql", "explain analyze delete from a"),
            ("psql", "\\! ls"),
            ("snow", "select 'a\\''; drop table x; --'"),
            ("psql", "select $$'$$; drop table x; --'"),
            ("snow", "select 1 // '\n; drop table x; --'"),
            ("bq", "select 1 # '\n; drop table x; --'"),
            ("dbt", "select {{ run_query('drop table a') }}"),
            ("dbt", "{% do run_query('x') %} select 1"),
            ("snow", "select system$cancel_all_queries(1)"),
            ("snow", "call proc()"),
            ("psql", "select 1 /* /* */ ' */; drop table x --'"),
        ]:
            with self.subTest(sql=sql):
                self.assertFalse(self.allowed(sql, engine))


class ProfileTest(unittest.TestCase):
    FOLDER = KIT / "skills/understand-data/scripts"

    def sql(self, *args, dialect="postgres", ok=True):
        result = subprocess.run(
            [sys.executable, str(self.FOLDER / "profile_sql.py"), args[0], "--dialect", dialect, *args[1:]],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout

    def test_results(self):

        db = sqlite3.connect(":memory:")
        db.executescript("""create table o (id int, cust text, qty int, email text);
            insert into o values (1,'a',5,'x@y'),(2,'b',0,'z@y'),(2,'',-3,null),(null,null,1,null);
            create table c (id text); insert into c values ('a'),('a'),('q');""")
        rows = db.execute(
            self.sql("columns", "--table", "o", "--columns", "cust:text,qty:number,email:text", "--mask", "email")
        ).fetchall()
        self.assertEqual(rows[0], ("cust", 4, 1, 1, None, None, 3, "", "b"))
        self.assertEqual(rows[1], ("qty", 4, 0, None, 1, 1, 4, "-3", "5"))
        self.assertEqual(rows[2][-2:], (None, None))
        self.assertEqual(db.execute(self.sql("key", "--table", "o", "--key", "id")).fetchone(), (4, 3, 1, 1, 2, 1))
        self.assertEqual(db.execute(self.sql("values", "--table", "o", "--column", "id")).fetchone(), (2, 2))
        self.assertEqual(
            db.execute(
                self.sql("relation", "--table", "o", "--key", "cust", "--parent", "c", "--parent-key", "id")
            ).fetchone(),
            (4, 1, 2, 1),
        )

    def test_query_tool_accepts_it(self):
        engines = {"postgres": "psql", "snowflake": "snow", "bigquery": "bq", "duckdb": "duckdb"}
        for dialect, engine in engines.items():
            for args in (
                ["columns", "--columns", "id:number,s:text,d:date,b:bool,j:other"],
                ["key", "--key", "id,s"],
                ["values", "--column", "s"],
                ["periods", "--date", "d"],
                ["relation", "--key", "id", "--parent", "a.c", "--parent-key", "id"],
            ):
                with self.subTest(dialect=dialect, part=args[0]):
                    sql = self.sql(args[0], "--table", "a.b", *args[1:], dialect=dialect)
                    result = subprocess.run(
                        [sys.executable, str(RUNNER), "--engine", engine, "--dry-run", sql],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_bad_names(self):
        self.sql("values", "--table", "a; select 1", "--column", "x", ok=False)
        self.sql("values", "--table", "a", "--column", "x) from b", ok=False)

    def test_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "a.csv")
            path.write_text("id,zip,email,amt\n1,00123,p@q.com,5\n1,00123,p@q.com,5\n2,99999,,N/A\n3,1\n")
            out = subprocess.run(
                [sys.executable, str(self.FOLDER / "profile_file.py"), str(path), "--key", "id"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
            self.assertIn("rows: 4", out)
            self.assertIn("'wrong number of columns': 1", out)
            self.assertIn("Exact duplicate rows: 1", out)
            self.assertIn("1 repeated rows, 0 with", out)
            self.assertIn("leading-zero code 2", out)
            self.assertNotIn("p@q.com", out)
            path = Path(folder, "b.jsonl")
            path.write_text('{"a": 1}\n{"a": 2, "b": null}\n{"b": "x"}\nbad\n')
            out = subprocess.run(
                [sys.executable, str(self.FOLDER / "profile_file.py"), str(path)],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
            self.assertIn("| a | 33.3 |", out)
            self.assertIn("| b | 66.7 |", out)


class UnstructuredTest(unittest.TestCase):
    FOLDER = KIT / "skills/understand-data/scripts"

    def run_script(self, name, path):
        return subprocess.run(
            [sys.executable, str(self.FOLDER / name), str(path)], capture_output=True, text=True, check=True
        ).stdout

    def test_nested_json(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "a.json")
            path.write_text(
                '[{"id": 1, "who": {"city": "X", "email": "p@q.com"}, "items": [1, 2]}, {"id": 2, "who": {}}]'
            )
            out = self.run_script("profile_file.py", path)
            self.assertIn("| who.city | 50.0 |", out)
            self.assertIn("list 1", out)
            self.assertNotIn("p@q.com", out)

    def test_folder(self):
        import zipfile

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.txt").write_text("Write to someone@example.com about card 4111 1111 1111 1111")
            (root / "copy.txt").write_bytes((root / "a.txt").read_bytes())
            (root / "empty.txt").touch()
            (root / "latin.txt").write_bytes("caf\u00e9 closed".encode("cp1252"))
            (root / "fake.pdf").write_bytes(b"\x89PNG\r\n\x1a\n0000")
            (root / "text.png").write_text("not an image")
            (root / "broken.docx").write_bytes(b"PK\x03\x04junk")
            with zipfile.ZipFile(root / "ok.docx", "w") as archive:
                archive.writestr("word/document.xml", "<w:t>hello</w:t><w:t>world</w:t>")
            out = self.run_script("profile_folder.py", root)
            for text in (
                "Files: 8",
                "Exact copies: 1",
                "| empty file | 1 |",
                "| text is not UTF-8 | 1 | latin.txt |",
                "| content doesn't match the extension | 2 |",
                "| office file locked or damaged | 1 | broken.docx |",
                "email 2",
                "card number 2",
            ):
                self.assertIn(text, out)
            self.assertNotIn("someone@", out)
            self.assertNotIn("4111", out)
