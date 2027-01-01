"""Tests for the hooks, query tool, installer and file formats. Run: python3 -m unittest discover tests"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / ".claude"
RUNNER = KIT / "skills/query-data/scripts/run_query.py"


def hook(name, event, project):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    result = subprocess.run([sys.executable, str(KIT / "hooks" / name)], input=json.dumps(event),
                            capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stderr
    return result.stdout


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
        self.check("ask", [
            'psql -c "DROP TABLE x"', 'psql -c "truncate orders"', 'psql -f bad.sql', 'psql < bad.sql',
            'bq query "delete from a.b where 1=1"', 'snow sql -q "update a.b set c = 1"',
            'snow sql -q "merge into t using s on t.a=s.a when matched then update set b=1"',
            'dbt run --full-refresh', 'dbt run --target prod', 'dbt build --target LIVE', 'snow dbt deploy p',
            'airflow dags backfill d', 'aws s3 rm s3://b/k', 'terraform destroy', 'bq rm a.b', 'kubectl delete pod x',
        ])

    def test_denies(self):
        self.check("deny", [
            'snow sql -q "insert into SRC_DB.a.b select 1"', 'snow sql -q "create or replace table src_db.a.b as select 1"',
            'snow sql -q "drop table if exists SRC_DB.a.b"', 'cat ~/.dbt/profiles.yml', 'cat .env', 'head .env.local',
            'base64 ~/keys/key.p8', 'snow dbt deploy p --force',
        ])

    def test_allows(self):
        self.check(None, [
            'psql -c "select * from orders limit 5"', 'psql -f good.sql', 'snow sql -q "select * from SRC_DB.a.b"',
            'snow sql -q "create table dev.a.b as select * from SRC_DB.a.b"', 'dbt test --target dev', 'dbt build --target dev',
            'grep -ri "drop table" .', 'git commit -m "drop table docs"', 'truncate -s 0 f.log', 'terraform plan',
            'aws s3 ls', 'cat .env.example', 'ls ~/.dbt', 'pytest', 'cat bad.sql', 'cat .envrc.md',
        ])

    def test_other_tools(self):
        self.assertEqual(self.decision("Read", {"file_path": "/h/.dbt/profiles.yml"}), "deny")
        self.assertIsNone(self.decision("Read", {"file_path": "/p/models/a.sql"}))
        self.assertEqual(self.decision("Write", {"file_path": "a.py", "content": "k = 'AKIA" + "A" * 16 + "'"}), "deny")
        self.assertEqual(self.decision("Write", {"file_path": "a.py", "content": "db_password = 'hunter2hunter2'"}), "ask")
        self.assertIsNone(self.decision("Write", {"file_path": "a.py", "content": "password = os.environ['DB_PASSWORD']"}))
        self.assertEqual(self.decision("mcp__db__run", {"sql": "delete from a"}), "ask")
        self.assertIsNone(self.decision("mcp__docs__write", {"content": "how to drop table safely"}))

    def test_broken_config_asks(self):
        (self.project / ".claude/data-guard.json").write_text("{")
        self.assertEqual(self.decision("Bash", {"command": "ls"}), "ask")


class OtherHooksTest(unittest.TestCase):
    def test_check_file(self):
        cases = {"a.py": ("def f(:", True), "b.py": ("x = 1\n", False), "c.json": ("{,}", True), "d.yml": ("a: [1", True),
                 "e.yml": ("a: \"{{ ref('x') }}\"\n", False), "f.sql": ("<<<<<<< HEAD\n", True), "g.sql": ("select 1", False)}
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


class QueryTest(unittest.TestCase):
    def allowed(self, sql, engine):
        return subprocess.run([sys.executable, str(RUNNER), "--engine", engine, "--dry-run", sql],
                              capture_output=True).returncode == 0

    def test_allowed(self):
        for engine, sql in [
            ("psql", "select * from orders limit 5;"), ("psql", "with a as (select 1) select * from a -- delete\n"),
            ("snow", "show tables"), ("snow", "select 'drop table x; delete' as note, updated_at from t"),
            ("dbt", "select * from {{ ref('orders') }}"), ("bq", "select * from `p.d.t`"), ("psql", "explain select 1"),
        ]:
            with self.subTest(sql=sql):
                self.assertTrue(self.allowed(sql, engine))

    def test_refused(self):
        for engine, sql in [
            ("psql", "delete from a"), ("psql", "select 1; drop table a"), ("psql", "with d as (delete from a returning *) select * from d"),
            ("psql", "select * into b from a"), ("psql", "explain analyze delete from a"), ("psql", "\\! ls"),
            ("snow", "select 'a\\''; drop table x; --'"), ("psql", "select $$'$$; drop table x; --'"),
            ("snow", "select 1 // '\n; drop table x; --'"), ("bq", "select 1 # '\n; drop table x; --'"),
            ("dbt", "select {{ run_query('drop table a') }}"), ("dbt", "{% do run_query('x') %} select 1"),
            ("snow", "select system$cancel_all_queries(1)"), ("snow", "call proc()"), ("psql", "select 1 /* /* */ ' */; drop table x --'"),
        ]:
            with self.subTest(sql=sql):
                self.assertFalse(self.allowed(sql, engine))


class ProfileTest(unittest.TestCase):
    FOLDER = KIT / "skills/understand-data/scripts"

    def sql(self, *args, dialect="postgres", ok=True):
        result = subprocess.run([sys.executable, str(self.FOLDER / "profile_sql.py"), args[0], "--dialect", dialect, *args[1:]],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout

    def test_results(self):
        import sqlite3
        db = sqlite3.connect(":memory:")
        db.executescript("""create table o (id int, cust text, qty int, email text);
            insert into o values (1,'a',5,'x@y'),(2,'b',0,'z@y'),(2,'',-3,null),(null,null,1,null);
            create table c (id text); insert into c values ('a'),('a'),('q');""")
        rows = db.execute(self.sql("columns", "--table", "o", "--columns", "cust:text,qty:number,email:text", "--mask", "email")).fetchall()
        self.assertEqual(rows[0], ("cust", 4, 1, 1, None, None, 3, "", "b"))
        self.assertEqual(rows[1], ("qty", 4, 0, None, 1, 1, 4, "-3", "5"))
        self.assertEqual(rows[2][-2:], (None, None))
        self.assertEqual(db.execute(self.sql("key", "--table", "o", "--key", "id")).fetchone(), (4, 3, 1, 1, 2, 1))
        self.assertEqual(db.execute(self.sql("values", "--table", "o", "--column", "id")).fetchone(), (2, 2))
        self.assertEqual(db.execute(self.sql("relation", "--table", "o", "--key", "cust", "--parent", "c", "--parent-key", "id")).fetchone(),
                         (4, 1, 2, 1))

    def test_query_tool_accepts_it(self):
        engines = {"postgres": "psql", "snowflake": "snow", "bigquery": "bq", "duckdb": "duckdb"}
        for dialect, engine in engines.items():
            for args in (["columns", "--columns", "id:number,s:text,d:date,b:bool,j:other"], ["key", "--key", "id,s"],
                         ["values", "--column", "s"], ["periods", "--date", "d"],
                         ["relation", "--key", "id", "--parent", "a.c", "--parent-key", "id"]):
                with self.subTest(dialect=dialect, part=args[0]):
                    sql = self.sql(args[0], "--table", "a.b", *args[1:], dialect=dialect)
                    result = subprocess.run([sys.executable, str(RUNNER), "--engine", engine, "--dry-run", sql], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_bad_names(self):
        self.sql("values", "--table", "a; select 1", "--column", "x", ok=False)
        self.sql("values", "--table", "a", "--column", "x) from b", ok=False)

    def test_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "a.csv")
            path.write_text("id,zip,email,amt\n1,00123,p@q.com,5\n1,00123,p@q.com,5\n2,99999,,N/A\n3,1\n")
            out = subprocess.run([sys.executable, str(self.FOLDER / "profile_file.py"), str(path), "--key", "id"],
                                 capture_output=True, text=True, check=True).stdout
            self.assertIn("rows: 4", out)
            self.assertIn("'wrong number of columns': 1", out)
            self.assertIn("Exact duplicate rows: 1", out)
            self.assertIn("1 repeated rows, 0 with", out)
            self.assertIn("leading-zero code 2", out)
            self.assertNotIn("p@q.com", out)
            path = Path(folder, "b.jsonl")
            path.write_text('{"a": 1}\n{"a": 2, "b": null}\n{"b": "x"}\nbad\n')
            out = subprocess.run([sys.executable, str(self.FOLDER / "profile_file.py"), str(path)],
                                 capture_output=True, text=True, check=True).stdout
            self.assertIn("| a | 33.3 |", out)
            self.assertIn("| b | 66.7 |", out)


class UnstructuredTest(unittest.TestCase):
    FOLDER = KIT / "skills/understand-data/scripts"

    def run_script(self, name, path):
        return subprocess.run([sys.executable, str(self.FOLDER / name), str(path)], capture_output=True, text=True, check=True).stdout

    def test_nested_json(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "a.json")
            path.write_text('[{"id": 1, "who": {"city": "X", "email": "p@q.com"}, "items": [1, 2]}, {"id": 2, "who": {}}]')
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
            for text in ("Files: 8", "Exact copies: 1", "| empty file | 1 |", "| text is not UTF-8 | 1 | latin.txt |",
                         "| content doesn't match the extension | 2 |", "| office file locked or damaged | 1 | broken.docx |",
                         "email 2", "card number 2"):
                self.assertIn(text, out)
            self.assertNotIn("someone@", out)
            self.assertNotIn("4111", out)


class KnowledgeTest(unittest.TestCase):
    SCRIPT = KIT / "skills/knowledge-base/scripts/kb.py"

    def kb(self, folder, *args, ok=True):
        result = subprocess.run([sys.executable, str(self.SCRIPT), *args], cwd=folder, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout + result.stderr

    def add(self, folder, title, *extra, scope="project", ok=True):
        return self.kb(folder, "add", "--kind", "use-case", "--title", title, "--subject", "sales.return_qty",
                       "--applies-to", scope, "--here", f"{title}: details", "--source", "user", *extra, ok=ok)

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


class MappingTest(unittest.TestCase):
    HEADER = "target_column,target_type,source_table,source_column,source_type,rule_type,transformation,empty_handling,status\n"

    def check(self, rows, *args):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "m.csv")
            path.write_text(self.HEADER + rows)
            result = subprocess.run([sys.executable, str(KIT / "skills/map-source-to-target/scripts/check_mapping.py"), str(path), *args],
                                    capture_output=True, text=True)
            self.assertNotIn("Traceback", result.stderr)
            return result.returncode, result.stdout + result.stderr

    def test_good(self):
        code, out = self.check('order_id,int,raw.o,id,int,direct,,reject,confirmed\n'
                               'total,decimal,raw.o,qty;price,int,derive,"round(qty * price, 2)",null,assumed\n'
                               'loaded_at,timestamp,,,,generated,load time,,confirmed\n',
                               "--source", "raw.o=id,qty,price,note", "--target", "order_id,total,loaded_at")
        self.assertEqual(code, 0, out)
        self.assertIn("confirm: total", out)
        self.assertIn("not used: raw.o.note", out)

    def test_bad(self):
        code, out = self.check("a,int,raw.o,id,text,direct,,reject,confirmed\na,int,raw.o,gone,int,derive,,,maybe\n"
                               "z,int,raw.x,id,int,direct,,null,confirmed\n",
                               "--source", "raw.o=id", "--target", "a,b")
        self.assertEqual(code, 1)
        for text in ("mapped 2 times", "use 'convert'", "needs a transformation", "no column 'gone'", "status must be",
                     "empty values", "raw.x wasn't given", "b: target column isn't mapped", "z: not a column"):
            self.assertIn(text, out)
        self.assertEqual(self.check("a,int\n")[0], 1)


class RequirementsTest(unittest.TestCase):
    FOLDER = KIT / "skills/gather-requirements"

    def check(self, text, stage):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "r.md")
            path.write_text(text)
            result = subprocess.run([sys.executable, str(self.FOLDER / "scripts/check_requirements.py"), str(path), "--stage", stage],
                                    capture_output=True, text=True)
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

        for text, expected in [(edit("P1", "confirmed", "assumed"), "P1 (critical"), (edit("B2", "| yes |", "|  |"), "B2 (marked confirmed"),
                               (edit("P1", "design!", "production"), "P1: 'Needed by' was changed"),
                               ("\n".join(x for x in lines if not x.startswith("| P3 |")), "P3: removed"),
                               (edit("B3", "yes", "a | b"), "B3: expected 6 cells")]:
            with self.subTest(expected=expected):
                code, out = self.check(text, "design")
                self.assertEqual(code, 1)
                self.assertIn(expected, out)
        code, out = self.check(edit("B2", "confirmed", "assumed"), "design")
        self.assertEqual(code, 0)
        self.assertIn("Assumed B2", out)


class VolumeTest(unittest.TestCase):
    def estimate(self, *args):
        return subprocess.run([sys.executable, str(KIT / "skills/data-engineer/scripts/estimate_volume.py"), *args],
                              capture_output=True, text=True)

    def test_numbers(self):
        out = self.estimate("--rows-per-day", "1000000", "--row-bytes", "1000", "--history-days", "100", "--growth", "0",
                            "--peak", "2", "--window-minutes", "100", "--rate-mb", "1").stdout
        self.assertIn("| Start | 1,000,000 | 1.0 GB | 100,000,000 | 25.0 GB |", out)
        self.assertIn("| 1 year | 1,000,000 | 1.0 GB | 465,000,000 | 116.2 GB |", out)
        self.assertIn("needs 0.33 MB/s", out)
        self.assertIn("takes 33 minutes: fits", out)
        self.assertIn("Initial history: 27.8 hours", out)
        self.assertIn("by day", out)

    def test_limits(self):
        small = self.estimate("--rows-per-day", "1000", "--row-bytes", "100", "--retention-days", "30", "--growth", "100").stdout
        self.assertIn("none needed", small)
        self.assertIn("| Start | 1,000 | 100.0 KB | 0 |", small)
        kept = self.estimate("--rows-per-day", "1000", "--row-bytes", "100", "--retention-days", "30", "--history-days", "90").stdout
        self.assertEqual(kept.count("| 30,000 |"), 3)
        slow = self.estimate("--rows-per-day", "1e9", "--row-bytes", "1000", "--rate-mb", "5").stdout
        self.assertIn("DOES NOT FIT", slow)
        self.assertIn("NEVER catch up", slow)
        self.assertNotEqual(self.estimate("--rows-per-day", "0", "--row-bytes", "1").returncode, 0)


class GovernanceTest(unittest.TestCase):
    HEADER = "column,classification,purpose,protection,who_can_read,retention,deletion,owner_role,status\n"

    def check(self, rows, columns=""):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "g.csv")
            path.write_text(self.HEADER + rows)
            result = subprocess.run([sys.executable, str(KIT / "skills/data-governance/scripts/check_governance.py"), str(path),
                                     "--columns", columns], capture_output=True, text=True)
            self.assertNotIn("Traceback", result.stderr)
            return result.returncode, result.stdout + result.stderr

    def test_good(self):
        code, out = self.check("id,internal,,none,,,,sales lead,assumed\n"
                               "email,personal,receipts,mask,support,2 years,delete by id,sales lead,confirmed\n"
                               "passport,restricted,,drop,,,,sales lead,confirmed\n"
                               "product_email_flag,internal,yes or no flag only,none,,,,sales lead,confirmed\n",
                               "id,email,passport,product_email_flag")
        self.assertEqual(code, 0, out)

    def test_gaps(self):
        code, out = self.check("email,internal,,none,,,,x,assumed\nphone,personal,,none,,,,,assumed\nold,public,,none,,,,x,confirmed\n",
                               "email,phone,amount")
        self.assertEqual(code, 1)
        for text in ("email: looks personal", "phone: personal data has no protection", "phone: deletion is missing",
                     "phone: owner_role is missing", "phone: personal data must be confirmed", "amount: not in the register",
                     "old: in the register but not"):
            self.assertIn(text, out)


class ContractTest(unittest.TestCase):
    FOLDER = KIT / "skills/data-contract"

    def check(self, text, *args, previous=None):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "new.yml")
            path.write_text(text)
            if previous:
                old = Path(folder, "old.yml")
                old.write_text(previous)
                args = (*args, "--previous", str(old))
            result = subprocess.run([sys.executable, str(self.FOLDER / "scripts/check_contract.py"), str(path), *args],
                                    capture_output=True, text=True)
            self.assertNotIn("Traceback", result.stderr)
            return result.returncode, result.stdout + result.stderr

    def setUp(self):
        self.good = (self.FOLDER / "contract.template.yml").read_text()

    def test_valid_and_invalid(self):
        self.assertEqual(self.check(self.good)[0], 0)
        code, out = self.check(self.good.replace("key: [order_id]", "key: [gone]").replace("version: 1.0.0", "version: 1"))
        self.assertEqual(code, 1)
        self.assertIn("key column gone", out)
        self.assertIn("version must look", out)
        self.assertEqual(self.check("- a")[0], 1)

    def test_export(self):
        import yaml
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder, "o.yaml")
            self.assertEqual(self.check(self.good, "--export-odcs", str(out))[0], 0)
            data = yaml.safe_load(out.read_text())
            self.assertEqual((data["kind"], data["schema"][0]["properties"][0]["logicalType"]), ("DataContract", "integer"))
            self.assertTrue(data["schema"][0]["properties"][0]["primaryKey"])

    def test_real_columns(self):
        self.assertEqual(self.check(self.good, "--columns", "ORDER_ID:int8,status:text")[0], 0)
        code, out = self.check(self.good, "--columns", "order_id:varchar,extra:decimal(10,2)")
        self.assertEqual(code, 1)
        for text in ("order_id: contract says bigint", "status: in the contract but not", "Note: extra"):
            self.assertIn(text, out)

    def test_versions(self):
        self.assertEqual(self.check(self.good, previous=self.good)[0], 0)
        broken = self.good.replace("[open, shipped, cancelled]", "[open, shipped, lost]").replace("freshness_hours: 24", "freshness_hours: 48")
        code, out = self.check(broken, previous=self.good)
        self.assertEqual(code, 1)
        for text in ("new values", "freshness_hours: 24 to 48", "2.0.0"):
            self.assertIn(text, out)
        self.assertEqual(self.check(broken.replace("version: 1.0.0", "version: 2.0.0"), previous=self.good)[0], 0)
        faster = self.good.replace("freshness_hours: 24", "freshness_hours: 12")
        self.assertIn("version must increase", self.check(faster, previous=self.good)[1])
        self.assertEqual(self.check(faster.replace("version: 1.0.0", "version: 1.1.0"), previous=self.good)[0], 0)


class CompareSchemaTest(unittest.TestCase):
    def run_script(self, old, new):
        return subprocess.run([sys.executable, str(KIT / "skills/data-contract/scripts/compare_schema.py"), "--old", old, "--new", new],
                              capture_output=True, text=True)

    def test_safe(self):
        for old, new in (("id:int,n:text", "ID:integer,n:string"), ("id:int", "id:bigint"), ("n:varchar(10)", "n:varchar(20)"),
                         ("n:varchar(10)", "n:text"), ("d:decimal(10,2)", "d:numeric(12,2)"), ("id:int", "id:int,note:text")):
            with self.subTest(new=new):
                self.assertEqual(self.run_script(old, new).returncode, 0)
        self.assertNotIn("order changed", self.run_script("a:int", "a:int,b:int").stdout)
        self.assertIn("order changed", self.run_script("a:int,b:int", "a:int,c:int,b:int").stdout)
        self.assertIn("order changed", self.run_script("a:int,b:int", "b:int,a:int").stdout)

    def test_breaking(self):
        for old, new in (("id:bigint", "id:int"), ("a:int,b:int", "a:int"), ("n:varchar(20)", "n:varchar(10)"), ("n:text", "n:varchar(10)"),
                         ("d:decimal(10,2)", "d:decimal(10,4)"), ("d:date", "d:timestamp"), ("id:int", "id:varchar")):
            with self.subTest(new=new):
                result = self.run_script(old, new)
                self.assertEqual(result.returncode, 1)
                self.assertIn("Breaking", result.stderr)
        self.assertEqual(self.run_script("id", "id:int").returncode, 2)


class EnvironmentTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / ".claude").mkdir()
        self.envs = [{"name": n, "database": f"DB_{n}", "source": "SRC_LIVE" if n == "prod" else "SRC_TEST", "identity": f"svc_{n}",
                      "data": "real" if n == "prod" else "masked", "approval": n == "prod", "production": n == "prod"}
                     for n in ("dev", "qa", "uat", "prod")]
        self.guard = {"read_only": ["SRC_TEST", "SRC_LIVE"], "production": ["prod", "DB_prod"]}

    def run_it(self, *args):
        (self.root / ".claude/environments.json").write_text(json.dumps(self.envs))
        (self.root / ".claude/data-guard.json").write_text(json.dumps(self.guard))
        result = subprocess.run([sys.executable, str(KIT / "skills/manage-environments/scripts/environments.py"), *args],
                                cwd=self.root, capture_output=True, text=True)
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
        for text in ("dev and qa share the database", "uat and prod share the identity", "qa reads the live source", "qa holds real data",
                     "must need approval", "add the source SRC_LIVE", "add DB_prod to production"):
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


class ComplianceTest(unittest.TestCase):
    FOLDER = KIT / "skills/compliance"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / "knowledge/compliance"
        self.data.mkdir(parents=True)
        self.catalogue = json.loads((self.FOLDER / "catalogue.json").read_text())

    def run_it(self, action, today="2027-01-10", script="compliance.py", args=None):
        command = [sys.executable, str(self.FOLDER / "scripts" / script), *(args or [action, "--today", today])]
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        self.assertNotIn("Traceback", result.stderr)
        return result.returncode, result.stdout + result.stderr

    def facts(self, default="no", confirmed=True, countries=None, other=None, regions=(), **answers):
        values = {**dict.fromkeys(self.catalogue["facts"], default), **answers}
        (self.data / "facts.json").write_text(json.dumps({"countries": dict(zip(("organisation", "people", "storage"), countries or (["US"],) * 3)),
                                                          "regions": [dict(zip(("use", "region", "country"), r)) for r in regions],
                                                          "other_laws": other or {}, "answers": values, "confirmed_by_role": "privacy" if confirmed else "",
                                                          "confirmed_on": "2027-01-05" if confirmed else ""}))

    def test_catalogue(self):
        for item in self.catalogue["frameworks"].values():
            self.assertTrue(set(item["needs"]) <= set(self.catalogue["facts"]))
            self.assertTrue(item["source"].startswith("https://"))
        used = set()
        for control in self.catalogue["controls"].values():
            self.assertTrue(set(control["frameworks"]) <= set(self.catalogue["frameworks"]))
            used |= set(control["frameworks"])
        self.assertEqual(used, set(self.catalogue["frameworks"]))

    def test_assess(self):
        self.facts(personal_data="yes", india_link="yes", eu_link="unknown", rbi_regulated="yes", countries=(["IN"], ["unknown"], ["IN"]))
        out = self.run_it("assess")[1]
        applies, rest = out.split("UNCLEAR")
        unclear, watch = rest.split("WATCH")
        self.assertIn("[dpdp;", applies)
        self.assertNotIn("[gdpr;", applies)
        self.assertIn("[gdpr;", unclear)
        self.assertIn("[rbi-data-governance;", watch.split("DOES NOT")[0])
        self.assertIn("hipaa", watch.split("DOES NOT")[1])

    def test_countries(self):
        unknown = {"personal_data": "yes"}
        self.facts(default="unknown", countries=(["IN"], ["de"], ["US"]), **unknown)
        applies, rest = self.run_it("assess")[1].split("UNCLEAR")
        self.assertIn("[dpdp;", applies)
        self.assertIn("[gdpr;", applies)
        self.assertNotIn("uk-gdpr", rest.split("DOES NOT")[0])
        self.assertIn("[hipaa;", rest)
        self.facts(default="unknown", countries=(["BR"],) * 3, **unknown)
        out = self.run_it("assess")[1]
        self.assertIn("CONFIRM AT SOURCE: BR", out)
        self.assertIn("LGPD", out)
        self.assertIn("[national-privacy;", out.split("UNCLEAR")[0])
        self.assertIn("C09", out.split("Controls needed")[1])
        self.assertIn("rbi-payments", out.split("DOES NOT")[1])
        self.assertIn("BR: law not confirmed", self.run_it("status")[1])
        self.facts(countries=(["BR"],) * 3, other={"BR": {"finding": "x", "source": "https://x", "checked": "2027-01-02"}})
        self.assertEqual(self.run_it("status")[0], 0)
        self.facts(countries=(["IN"],) * 3)
        self.assertIn("india_link is 'no'", self.run_it("assess")[1])
        self.facts(countries=(["UK"],) * 3)
        self.assertIn("GB for the UK", self.run_it("assess")[1])
        self.facts(countries=(["US"], ["unknown"], ["US"]))
        self.assertIn("aren't all settled", self.run_it("status")[1])

    def test_country_list(self):
        world = json.loads((self.FOLDER / "countries.json").read_text())["countries"]
        self.assertGreater(len(world), 200)
        for code, item in world.items():
            self.assertTrue(re.fullmatch("[A-Z]{2}", code) and item["name"] and item["profile"].startswith("https://"), code)
            self.assertTrue(item["law"] or item["status"] == "no general law found" or item["authority"] is None, code)
        out = self.run_it("", args=["country", "jp", "brazil", "Atlantis"])[1]
        for text in ("JP Japan: in force", "BR Brazil", "adequacy decision", "Atlantis: not in the list"):
            self.assertIn(text, out)
        self.facts(default="unknown", personal_data="yes", countries=(["BO"],) * 3)
        out = self.run_it("assess")[1]
        self.assertIn("no general law found", out)
        self.assertIn("national-privacy", out.split("DOES NOT APPLY")[1])

    def test_regions(self):
        base = {"personal_data": "yes", "india_link": "yes", "india_payment_data": "yes", "countries": (["IN"], ["IN"], ["IN"])}
        home = [("primary", "ap-south-1", "IN"), ("logs", "ap-south-1", "IN")]
        self.facts(**base, regions=home)
        self.assertIn("not decided for: backup", self.run_it("status")[1])
        self.facts(**base, regions=[*home, ("backup", "us-east-1", "IN")])
        out = self.run_it("assess")[1]
        for text in ("this region is in US, not IN", "add US to countries.storage", "stored only in India"):
            self.assertIn(text, out)
        self.facts(**base, regions=[*home, ("backup", "ap-south-2", "IN")])
        self.assertNotIn("REGION PROBLEM", self.run_it("assess")[1])
        (self.root / "a.tf").write_text('region = "ap-south-1"\nregion = "eu-west-1"\n')
        out = self.run_it("", script="lint_privacy.py", args=["a.tf"])[1]
        self.assertIn("a.tf:2: region eu-west-1", out)
        self.assertIn("1 possible", out)

    def test_country_hints(self):
        (self.root / "main.tf").write_text('region = "ap-south-1"\n')
        (self.root / "a.sql").write_text("select gstin, 'INR' from x\n")
        (self.root / "profiles.yml").write_text("region: us-east-1\n")
        out = self.run_it("", script="find_countries.py", args=["."])[1]
        for text in ("IN: storage region ap-south-1, 1 times, first at main.tf:1", "IN: currency INR", "IN: field name gstin", "confirm with the user"):
            self.assertIn(text, out)
        self.assertNotIn("US", out)
        self.facts(countries=(["IN"], ["IN"], ["IN"]))
        (self.root / "dbt_project.yml").write_text("name: x")
        self.assertIn("Countries: organisation: IN", hook("detect_stack.py", {}, self.root))

    def test_nothing_applies(self):
        self.facts()
        self.assertIn("Controls needed: none", self.run_it("assess")[1])
        self.assertEqual(self.run_it("status")[0], 0)

    def test_register_and_status(self):
        import csv
        self.facts(card_data="yes")
        self.run_it("register")
        code, out = self.run_it("status")
        self.assertEqual(code, 1)
        self.assertIn("C20 Card data: gap", out)
        path = self.data / "register.csv"
        rows = list(csv.DictReader(path.read_text().splitlines()))
        for row in rows:
            row.update(status="implemented", evidence="test 12", owner_role="security", last_checked="2027-01-02", next_check="2027-04-02")
        with path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        self.assertEqual(self.run_it("status")[0], 0)
        self.assertIn("overdue", self.run_it("status", today="2027-05-01")[1])
        self.assertIn("Recheck the source", self.run_it("status", today="2027-12-01")[1])
        self.facts(card_data="yes", personal_data="yes", eu_link="yes", confirmed=False)
        self.run_it("register")
        out = self.run_it("status")[1]
        self.assertIn("C16 Records of processing: gap", out)
        self.assertIn("hasn't been confirmed", out)
        self.assertNotIn("C20", out)
        self.assertIn("test 12", path.read_text())

    def test_lint(self):
        for name, text in {"models/marts/a.sql": "select *\nfrom x\n", "models/marts/b.sql": "select email,\n mask(phone_number) as phone_number,\n"
                           " customer_name -- privacy-ok: public register\nfrom x", "models/raw/c.sql": "select email, md5(email) from x",
                           "infra/d.tf": 'region = "us-east-1"\nacl = "public-read"\nregion = "ap-south-1"\n'}.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        code, out = self.run_it("", script="lint_privacy.py", args=["models", "infra", "--allow-region", "ap-south-1"])
        self.assertEqual(code, 1)
        for text in ("a.sql:1: SELECT *", "b.sql:1: 'email'", "c.sql:1: plain hash", "d.tf:1: region us-east-1", "d.tf:2: storage"):
            self.assertIn(text, out)
        self.assertIn("5 possible problems", out)


class ReportTest(unittest.TestCase):
    SCRIPT = KIT / "skills/share-report/scripts/report.py"

    def run_it(self, folder, *args, ok=True):
        result = subprocess.run([sys.executable, str(self.SCRIPT), *args], cwd=folder, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr)

    def test_page(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "a.md").write_text("# Orders <b>\n\nText with **bold**, `a < b` and [x](javascript:alert(1)) [y](https://e.org).\n\n"
                                            "## One\n| T | S |\n| --- | --- |\n| a \\| b | STOP |\n\n- p\n- q\n\n<script>x</script>\n\n```\n<i>\n```\n")
            self.run_it(folder, "page", "a.md", "--out", "out/a.html")
            text = Path(folder, "out/a.html").read_text()
            for part in ("Orders &lt;b&gt;", "<strong>bold</strong>", "<code>a &lt; b</code>", 'href="https://e.org"', "<td>a | b</td>",
                         '<span class="bad">STOP</span>', "<li>p</li><li>q</li>", "&lt;script&gt;", "<pre><code>&lt;i&gt;"):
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


class LineageTest(unittest.TestCase):
    def test_lineage(self):
        files = {"models/stg_orders.sql": "select id, status from {{ source('shop', 'orders') }}",
                 "models/fct_orders.sql": "-- from ghost\nwith s as (select * from {{ ref('stg_orders') }}),\nc as (select 1 from raw.customers)\nselect status from s join c",
                 "etl/load.sql": "insert into mart.daily\nselect extract(day from ts) as d from analytics.fct_orders",
                 "etl/job.py": "df = spark.table('mart.daily')\ndf.write.saveAsTable('ml.features')\n",
                 "models/schema.yml": "models:\n  - name: fct_orders\n"}
        with tempfile.TemporaryDirectory() as folder:
            for name, text in files.items():
                path = Path(folder, name)
                path.parent.mkdir(exist_ok=True)
                path.write_text(text)

            def run(*args):
                return subprocess.run([sys.executable, str(KIT / "skills/impact-analysis/scripts/lineage.py"), *args], cwd=folder,
                                      capture_output=True, text=True)
            out = run("FCT_ORDERS", "--column", "status").stdout
            for part in ("| 1 | stg_orders | fct_orders | models/fct_orders.sql:2 |", "| 1 | customers |", "| 2 | orders | stg_orders |",
                         "| 1 | daily | fct_orders | etl/load.sql:2 |", "| 2 | features | daily | etl/job.py:1 |",
                         "models/fct_orders.sql:4: select status", "SELECT * hides", "- models/schema.yml"):
                self.assertIn(part, out)
            self.assertNotIn("ghost", out)
            self.assertNotIn("| s |", out)
            self.assertEqual(run("nope").returncode, 1)
            self.assertIn("| daily | etl/load.sql | fct_orders |", run("--all").stdout.replace("fct_orders, ts", "fct_orders"))


class ChangelogTest(unittest.TestCase):
    def test_changelog(self):
        scripts = KIT / "skills/knowledge-base/scripts"
        with tempfile.TemporaryDirectory() as folder:
            def run(name, *args):
                return subprocess.run([sys.executable, str(scripts / name), *args], cwd=folder, capture_output=True, text=True)

            def add(title, *args, objects="mart.sales"):
                return run("changelog.py", "add", "--pipeline", "daily, " + objects[5:], "--type", "changed", "--title", title, "--objects", objects, "--what", "a to b",
                           "--why", "asked", "--numbers", "none", "--approved-by", "owner", *args)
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


class ExperimentTest(unittest.TestCase):
    def run_script(self, *args):
        return subprocess.run([sys.executable, str(KIT / "skills/run-experiment/scripts/experiment.py"), *args], capture_output=True, text=True)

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
        self.assertIn("doesn't prove the groups are equal", self.run_script("compare", "--a", "1000/10000", "--b", "1010/10000").stdout)
        self.assertIn("p = 0.0", self.run_script("compare", "--a", "50,10,1000", "--b", "51,10,1000").stdout)
        self.assertIn("assignment or tracking", self.run_script("compare", "--a", "1000/10000", "--b", "1100/11000").stderr)
        self.assertIn("Too few", self.run_script("compare", "--a", "3/50", "--b", "9/50").stderr)
        self.assertNotEqual(self.run_script("compare", "--a", "5/4", "--b", "1/4").returncode, 0)


class EvaluateTest(unittest.TestCase):
    def run_script(self, text, *args):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "p.csv")
            path.write_text(text)
            return subprocess.run([sys.executable, str(KIT / "skills/build-model/scripts/evaluate.py"), str(path), *args],
                                  capture_output=True, text=True)

    def test_number(self):
        text = "actual,predicted,naive,region\n10,12,14,n\n20,19,26,n\n30,30,24,s\n"
        good = self.run_script(text, "--kind", "number", "--baseline", "naive", "--group", "region")
        self.assertEqual(good.returncode, 0, good.stderr)
        for part in ("| average error | 1 | 5.333 |", "| error as share of actual | 0.05 | 0.2667 |", "| bias | 0.3333 | 1.333 |",
                     "| s | 1 (few rows) | 0 |", "81.2% lower"):
            self.assertIn(part, good.stdout)
        worse = self.run_script(text.replace("predicted,naive", "naive,predicted"), "--kind", "number", "--baseline", "naive")
        self.assertEqual(worse.returncode, 1)
        self.assertIn("Use the simple method", worse.stderr)
        self.assertIn("Line 3", self.run_script("actual,predicted\n1,1\n2,\n", "--kind", "number").stderr)

    def test_yes_no(self):
        text = "actual,predicted,base\n0,0.1,0.5\n0,0.4,0.5\n1,0.35,0.5\n1,0.8,0.5\n"
        out = self.run_script(text, "--kind", "yes-no", "--baseline", "base").stdout
        # Of four yes-no pairs three are in the right order; Brier = (0.01 + 0.16 + 0.4225 + 0.04) / 4
        for part in ("| ranking (AUC) | 0.75 | 0.5 |", "| probability error (Brier) | 0.1581 | 0.25 |", "| cases found (recall) | 0.5 | 1 |",
                     "| 80-90% | 1 |"):
            self.assertIn(part, out)
        self.assertIn("0 or 1", self.run_script("actual,predicted\n2,0.5\n", "--kind", "yes-no").stderr)


class ReconcileTest(unittest.TestCase):
    SCRIPT = KIT / "skills/reconcile/scripts/reconcile.py"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def run_script(self, *args):
        return subprocess.run([sys.executable, str(self.SCRIPT), *map(str, args)], capture_output=True, text=True, cwd=self.folder)

    def query(self, *args):
        """Generate the SQL, check that the query tool accepts it, and run it."""
        made = self.run_script("sql", args[0], "--a", "src", "--b", "tgt", *args[1:])
        self.assertEqual(made.returncode, 0, made.stderr)
        checked = subprocess.run([sys.executable, str(RUNNER), "--engine", "psql", "--dry-run", made.stdout], capture_output=True, text=True)
        self.assertEqual(checked.returncode, 0, checked.stderr + made.stdout)
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("""create table src (id, day, amount, status); create table tgt (order_id, day, amount, status);
            insert into src values (1,'d1',10,'x'), (2,'d1',20,'x'), (3,'d2',30,null), (4,'d2',40,'x'), (5,'d3',5,'x'), (null,'d3',1,'x');
            insert into tgt values (1,'d1',20,'x'), (2,'d1',10,'x'), (3,'d2',30.004,'y'), (4,'d2',40,'x'), (4,'d2',40,'x'), (9,'d3',5,'x');""")
        return db.execute(made.stdout).fetchall()

    def test_totals(self):
        self.assertEqual(self.query("totals", "--sum", "amount", "--slice", "day", "--where", "day < 'd3'"),
                         [("d1", 2, 2, 0, 30, 30, 0), ("d2", 2, 3, -1, 70, 110.004, 70 - 110.004)])
        self.assertEqual(self.query("totals"), [(6, 6, 0)])
        self.assertEqual(self.query("totals", "--where-a", "id = 1", "--where-b", "day = 'none'"), [(1, 0, 1)])

    def test_keys(self):
        self.assertEqual(dict(self.query("keys", "--key", "id:order_id")), {
            "keys only in a": 2, "keys only in b": 1, "repeated keys in a": 0, "repeated keys in b": 1,
            "rows with an empty key in a": 1, "rows with an empty key in b": 0})
        self.assertEqual(set(self.query("rows", "--key", "id:order_id")), {("only in a", 5), ("only in a", None), ("only in b", 9)})

    def test_values(self):
        base = ("values", "--key", "id:order_id", "--compare", "amount,status")
        self.assertEqual(self.query(*base), [(5, 3, 1)])
        self.assertEqual(self.query(*base, "--tolerance", "amount=0.01"), [(5, 2, 1)])
        self.assertEqual(self.query(*base, "--tolerance", "amount=100%"), [(5, 0, 1)])

    def test_bad_input(self):
        self.assertNotEqual(self.run_script("sql", "keys", "--a", "x; drop table y", "--b", "z", "--key", "id").returncode, 0)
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
        return subprocess.run([sys.executable, str(self.FOLDER / "scripts/alerts.py"), *map(str, args)], capture_output=True, text=True)

    def test_check(self):
        template = self.FOLDER / "alerts.template.csv"
        good = self.run_script("check", template, "--pipelines", "orders_daily")
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn("never tested", good.stdout)
        self.assertIn("stock: no alert when it never starts", self.run_script("check", template, "--pipelines", "stock").stderr)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "a.csv")
            path.write_text(template.read_text().splitlines()[0] + "\np,failure,Any,urgent,jo@x.org,https://hook/1,,,2026-01-01\n")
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
            done = "".join(line.replace(",planned,,", ",passed,run 7,v2") if ",qa," in line else line
                           for line in made.stdout.splitlines(True))
            good = check(done)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertIn("later environment: downstream", good.stdout)
            self.assertIn("peak: not run yet", check(done, "prod").stderr)
            self.assertIn("rerun: passed on version v2, not v3", check(done, version="v3").stderr)
            self.assertIn("passed without evidence", check(done.replace("run 7", "", 1)).stderr)
            self.assertIn("requires a reason", check(done.replace("passed,run 7", "not needed,", 1)).stderr)
            self.assertIn("rollback: failed", check("".join(
                line.replace("planned", "failed") if line.startswith("rollback") else line for line in done.splitlines(True))).stderr)
            self.assertIn("rerun: missing", check("".join(
                line for line in done.splitlines(True) if not line.startswith("rerun"))).stderr)


class InstallTest(unittest.TestCase):
    def run_install(self, *args, home=None):
        env = {**os.environ, **({"HOME": str(home)} if home else {})}
        return subprocess.run([sys.executable, str(ROOT / "install.py"), *map(str, args)],
                              capture_output=True, text=True, env=env, check=True).stdout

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


if __name__ == "__main__":
    unittest.main()
