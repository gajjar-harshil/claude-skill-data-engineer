"""Tests for governance, contracts and compliance."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import KIT, hook


class GovernanceTest(unittest.TestCase):
    HEADER = "column,classification,purpose,protection,who_can_read,retention,deletion,owner_role,status\n"

    def check(self, rows, columns=""):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "g.csv")
            path.write_text(self.HEADER + rows)
            result = subprocess.run(
                [
                    sys.executable,
                    str(KIT / "skills/data-governance/scripts/check_governance.py"),
                    str(path),
                    "--columns",
                    columns,
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotIn("Traceback", result.stderr)
            return result.returncode, result.stdout + result.stderr

    def test_good(self):
        code, out = self.check(
            "id,internal,,none,,,,sales lead,assumed\n"
            "email,personal,receipts,mask,support,2 years,delete by id,sales lead,confirmed\n"
            "passport,restricted,,drop,,,,sales lead,confirmed\n"
            "product_email_flag,internal,yes or no flag only,none,,,,sales lead,confirmed\n",
            "id,email,passport,product_email_flag",
        )
        self.assertEqual(code, 0, out)

    def test_gaps(self):
        code, out = self.check(
            "email,internal,,none,,,,x,assumed\nphone,personal,,none,,,,,assumed\nold,public,,none,,,,x,confirmed\n",
            "email,phone,amount",
        )
        self.assertEqual(code, 1)
        for text in (
            "email: looks personal",
            "phone: personal data has no protection",
            "phone: deletion is missing",
            "phone: owner_role is missing",
            "phone: personal data must be confirmed",
            "amount: not in the register",
            "old: in the register but not",
        ):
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
            result = subprocess.run(
                [sys.executable, str(self.FOLDER / "scripts/check_contract.py"), str(path), *args],
                capture_output=True,
                text=True,
            )
            self.assertNotIn("Traceback", result.stderr)
            return result.returncode, result.stdout + result.stderr

    def setUp(self):
        self.good = (self.FOLDER / "contract.template.yml").read_text()

    def test_valid_and_invalid(self):
        self.assertEqual(self.check(self.good)[0], 0)
        code, out = self.check(
            self.good.replace("key: [order_id]", "key: [gone]").replace("version: 1.0.0", "version: 1")
        )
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
            self.assertEqual(
                (data["kind"], data["schema"][0]["properties"][0]["logicalType"]), ("DataContract", "integer")
            )
            self.assertTrue(data["schema"][0]["properties"][0]["primaryKey"])

    def test_real_columns(self):
        self.assertEqual(self.check(self.good, "--columns", "ORDER_ID:int8,status:text")[0], 0)
        code, out = self.check(self.good, "--columns", "order_id:varchar,extra:decimal(10,2)")
        self.assertEqual(code, 1)
        for text in ("order_id: contract says bigint", "status: in the contract but not", "Note: extra"):
            self.assertIn(text, out)

    def test_versions(self):
        self.assertEqual(self.check(self.good, previous=self.good)[0], 0)
        broken = self.good.replace("[open, shipped, cancelled]", "[open, shipped, lost]").replace(
            "freshness_hours: 24", "freshness_hours: 48"
        )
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
        return subprocess.run(
            [sys.executable, str(KIT / "skills/data-contract/scripts/compare_schema.py"), "--old", old, "--new", new],
            capture_output=True,
            text=True,
        )

    def test_safe(self):
        for old, new in (
            ("id:int,n:text", "ID:integer,n:string"),
            ("id:int", "id:bigint"),
            ("n:varchar(10)", "n:varchar(20)"),
            ("n:varchar(10)", "n:text"),
            ("d:decimal(10,2)", "d:numeric(12,2)"),
            ("id:int", "id:int,note:text"),
        ):
            with self.subTest(new=new):
                self.assertEqual(self.run_script(old, new).returncode, 0)
        self.assertNotIn("order changed", self.run_script("a:int", "a:int,b:int").stdout)
        self.assertIn("order changed", self.run_script("a:int,b:int", "a:int,c:int,b:int").stdout)
        self.assertIn("order changed", self.run_script("a:int,b:int", "b:int,a:int").stdout)

    def test_breaking(self):
        for old, new in (
            ("id:bigint", "id:int"),
            ("a:int,b:int", "a:int"),
            ("n:varchar(20)", "n:varchar(10)"),
            ("n:text", "n:varchar(10)"),
            ("d:decimal(10,2)", "d:decimal(10,4)"),
            ("d:date", "d:timestamp"),
            ("id:int", "id:varchar"),
        ):
            with self.subTest(new=new):
                result = self.run_script(old, new)
                self.assertEqual(result.returncode, 1)
                self.assertIn("Breaking", result.stderr)
        self.assertEqual(self.run_script("id", "id:int").returncode, 2)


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
        (self.data / "facts.json").write_text(
            json.dumps(
                {
                    "countries": dict(
                        zip(("organisation", "people", "storage"), countries or (["US"],) * 3, strict=True)
                    ),
                    "regions": [dict(zip(("use", "region", "country"), r, strict=True)) for r in regions],
                    "other_laws": other or {},
                    "answers": values,
                    "confirmed_by_role": "privacy" if confirmed else "",
                    "confirmed_on": "2027-01-05" if confirmed else "",
                }
            )
        )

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
        self.facts(
            personal_data="yes",
            india_link="yes",
            eu_link="unknown",
            rbi_regulated="yes",
            countries=(["IN"], ["unknown"], ["IN"]),
        )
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
        self.facts(
            countries=(["BR"],) * 3, other={"BR": {"finding": "x", "source": "https://x", "checked": "2027-01-02"}}
        )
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
            self.assertTrue(
                re.fullmatch("[A-Z]{2}", code) and item["name"] and item["profile"].startswith("https://"), code
            )
            self.assertTrue(item["law"] or item["status"] == "no general law found" or item["authority"] is None, code)
        out = self.run_it("", args=["country", "jp", "brazil", "Atlantis"])[1]
        for text in ("JP Japan: in force", "BR Brazil", "adequacy decision", "Atlantis: not in the list"):
            self.assertIn(text, out)
        self.facts(default="unknown", personal_data="yes", countries=(["BO"],) * 3)
        out = self.run_it("assess")[1]
        self.assertIn("no general law found", out)
        self.assertIn("national-privacy", out.split("DOES NOT APPLY")[1])

    def test_regions(self):
        base = {
            "personal_data": "yes",
            "india_link": "yes",
            "india_payment_data": "yes",
            "countries": (["IN"], ["IN"], ["IN"]),
        }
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
        for text in (
            "IN: storage region ap-south-1, 1 times, first at main.tf:1",
            "IN: currency INR",
            "IN: field name gstin",
            "confirm with the user",
        ):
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
            row.update(
                status="implemented",
                evidence="test 12",
                owner_role="security",
                last_checked="2027-01-02",
                next_check="2027-04-02",
            )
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
        for name, text in {
            "models/marts/a.sql": "select *\nfrom x\n",
            "models/marts/b.sql": "select email,\n mask(phone_number) as phone_number,\n"
            " customer_name -- privacy-ok: public register\nfrom x",
            "models/raw/c.sql": "select email, md5(email) from x",
            "infra/d.tf": 'region = "us-east-1"\nacl = "public-read"\nregion = "ap-south-1"\n',
        }.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        code, out = self.run_it("", script="lint_privacy.py", args=["models", "infra", "--allow-region", "ap-south-1"])
        self.assertEqual(code, 1)
        for text in (
            "a.sql:1: SELECT *",
            "b.sql:1: 'email'",
            "c.sql:1: plain hash",
            "d.tf:1: region us-east-1",
            "d.tf:2: storage",
        ):
            self.assertIn(text, out)
        self.assertIn("5 possible problems", out)
