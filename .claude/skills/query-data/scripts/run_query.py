#!/usr/bin/env python3
"""Run one read-only SQL query through a command-line client that is already set up.

    run_query.py --engine psql --connection service=dev "select count(*) from orders"
    run_query.py --engine snow --connection dev --file check.sql
    run_query.py --engine bq --connection my-project --max-gb 5 "select ..."
    run_query.py --engine dbt --connection dev "select * from {{ ref('orders') }}"
    run_query.py --engine duckdb --connection local.duckdb "select ..."

The client handles sign-in, so no credentials pass through this script.
The check is conservative and may refuse unusual but harmless SQL. It is not a
replacement for a read-only database role.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

START = re.compile(r"\s*\(*\s*(select|with|show|describe|desc|explain)\b", re.I)
WRITES = re.compile(
    r"\b(insert|update|delete|merge|drop|truncate|alter|create|replace\s+(table|view)|grant|revoke|copy|call|execute|exec|"
    r"into|put|get\s+@|remove|unload|export|attach|install|load|vacuum|set|use|begin|commit|undrop|"
    r"nextval|setval|pg_terminate_backend|pg_cancel_backend|dblink\w*|pg_read_file|lo_\w+)\b|system\$",
    re.I,
)
TOKENS = re.compile(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`|--[^\n]*|/\*.*?\*/", re.S)


def refusal(sql, engine):
    """Return why the SQL is refused, or None when it looks read-only."""
    if "\\'" in sql or '\\"' in sql or re.search(r"\$\w*\$", sql):
        return "backslash-escaped quotes and dollar quoting are not supported"
    if engine != "psql" and ("'''" in sql or '"""' in sql):
        return "triple quotes are not supported"
    if re.search(r"(?m)^\s*[!\\]", sql):
        return "client commands are not allowed"
    if "{%" in sql or "{#" in sql:
        return "Jinja blocks are not allowed"
    for body in re.findall(r"\{\{(.*?)\}\}", sql, re.S):
        if not re.fullmatch(r"\s*(ref|source)\(\s*'[\w.-]+'\s*(,\s*'[\w.-]+'\s*)?\)\s*", body):
            return "only ref() and source() are allowed in Jinja"
    if any("/*" in t[2:] for t in TOKENS.findall(sql) if t.startswith("/*")):
        return "nested comments are not supported"
    plain = TOKENS.sub(lambda m: " " if m[0][:2] in ("--", "/*") else " x ", sql).strip()
    if re.search(r"['\"`]|/\*", plain):
        return "unbalanced quotes or comments"
    if engine != "psql" and re.search(r"#|//", plain):
        return "use -- for comments"
    if ";" in plain.rstrip("; \n\t"):
        return "only one statement is allowed"
    if not START.match(plain):
        return "it must start with SELECT, WITH, SHOW, DESCRIBE or EXPLAIN"
    hit = WRITES.search(plain)
    return f"it contains '{hit[0]}'" if hit else None


def build(engine, connection, sql, rows, max_gb):
    env = dict(os.environ)
    if engine == "psql":
        env["PGOPTIONS"] = (env.get("PGOPTIONS", "") + " -c default_transaction_read_only=on").strip()
        return ["psql", "-X", "-v", "ON_ERROR_STOP=1", *(["-d", connection] if connection else []), "-c", sql], env
    if engine == "snow":
        return [
            "snow",
            "sql",
            *(["--connection", connection] if connection else []),
            "--enable-templating",
            "NONE",
            "-q",
            sql,
        ], env
    if engine == "bq":
        return [
            "bq",
            *([f"--project_id={connection}"] if connection else []),
            "query",
            "--use_legacy_sql=false",
            f"--max_rows={rows}",
            f"--maximum_bytes_billed={int(max_gb * 1024**3)}",
            sql,
        ], env
    if engine == "dbt":
        return [
            "dbt",
            "show",
            *(["--target", connection] if connection else []),
            "--limit",
            str(rows),
            "--inline",
            sql.strip().rstrip(";"),
        ], env
    return ["duckdb", "-readonly", *([connection] if connection else []), "-c", sql], env


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sql", nargs="?")
    parser.add_argument("--file", type=Path)
    parser.add_argument("--engine", required=True, choices=["psql", "snow", "bq", "dbt", "duckdb"])
    parser.add_argument(
        "--connection", help="connection, service, project, dbt target or file, depending on the engine"
    )
    parser.add_argument("--rows", type=int, default=100, help="most rows (or output lines) to print")
    parser.add_argument("--max-gb", type=float, default=10, help="BigQuery only: refuse to bill more than this")
    parser.add_argument("--timeout", type=int, default=300, help="seconds before the client is stopped")
    parser.add_argument("--dry-run", action="store_true", help="check the SQL without running it")
    args = parser.parse_args()
    if bool(args.sql) == bool(args.file):
        parser.error("give the SQL as an argument or with --file, not both")
    sql = args.sql or args.file.read_text()

    reason = refusal(sql, args.engine)
    if reason:
        sys.exit(f"Refused: {reason}.")
    if args.dry_run:
        print("OK: looks read-only.")
        return
    command, env = build(args.engine, args.connection, sql, args.rows, args.max_gb)
    try:
        result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=args.timeout)
    except FileNotFoundError:
        sys.exit(f"The '{command[0]}' client is not installed.")
    except subprocess.TimeoutExpired:
        sys.exit(f"Stopped waiting after {args.timeout}s. The query may still be running on the server.")
    lines = result.stdout.splitlines()
    print("\n".join(lines[: args.rows + 10]))
    if len(lines) > args.rows + 10:
        print(f"... {len(lines) - args.rows - 10} more lines not shown")
    if result.returncode:
        sys.exit(result.stderr.strip() or f"{command[0]} failed with exit code {result.returncode}")


if __name__ == "__main__":
    main()
