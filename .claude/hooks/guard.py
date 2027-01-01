#!/usr/bin/env python3
"""PreToolUse hook that protects data and credentials.

deny: writes to read-only databases, reading credential files, saving real keys
ask:  destructive SQL, deploys, infrastructure changes, bulk deletion

Per-project settings are read from .claude/data-guard.json:
    {"read_only": ["SOURCE_DB"], "production": ["prod", "ANALYTICS_PRD"]}

This is a safety net, not a security boundary. It cannot see SQL that a Python
script or a remote job builds at run time. Use database roles for real protection.
"""

import json
import os
import re
import sys
from pathlib import Path

FLAGS = re.I | re.S

SQL_RUNNER = re.compile(
    r"\b(psql|snow|snowsql|bq|mysql|mariadb|sqlcmd|databricks|duckdb|sqlite3|trino|presto|beeline|hive|"
    r"spark-sql|clickhouse(-client)?|athena|redshift-data|dbt|python[\d.]*|bash|sh|xargs)\b",
    re.I,
)

SQL_RULES = [
    (
        r"\bdrop\s+(table|schema|database|view|materialized\s+view|dynamic\s+table|column|stage|task|stream|pipe)\b",
        "DROP",
    ),
    (r"\btruncate\s+(table\s+)?[a-z_\"`\[]", "TRUNCATE"),
    (r"\bdelete\s+from\b", "DELETE"),
    (r"\bupdate\s+[\w.\"`\[\]]+\s+(as\s+\w+\s+)?set\b", "UPDATE"),
    (r"\bmerge\s+into\b", "MERGE"),
    (r"\binsert\s+overwrite\b", "INSERT OVERWRITE"),
    (r"\bcreate\s+or\s+replace\s+(transient\s+|temporary\s+|temp\s+)?(table|schema|database)\b", "CREATE OR REPLACE"),
    (r"\balter\s+table\b", "ALTER TABLE"),
    (r"\b(grant|revoke)\s+[\w\s,]+\s+on\b", "permission change"),
]

COMMAND_RULES = [
    (r"\bdbt\b.*--full-refresh\b", "dbt full refresh"),
    (r"\bdbt\b.*(--target|-t)[\s=]+[\"']?pr(o)?d", "dbt against production"),
    (r"\bsnow\s+dbt\s+deploy\b", "deploy"),
    (r"\bdatabricks\s+bundle\s+(deploy|destroy)\b", "deploy"),
    (r"\bairflow\b.*\b(backfill|clear)\b", "Airflow backfill or clear"),
    (r"\b(terraform|tofu)\b.*\b(apply|destroy)\b", "infrastructure change"),
    (r"\bkubectl\s+(delete|apply)\b|\bhelm\s+(upgrade|uninstall)\b", "cluster change"),
    (r"\baws\s+s3\s+(rm|rb|mv)\b|\baws\s+s3\s+sync\b.*--delete", "S3 deletion"),
    (r"\bgsutil\b.*\s(rm|rb)\b|\bgcloud\s+storage\s+rm\b", "GCS deletion"),
    (r"\baz\s+storage\b.*\bdelete", "Azure storage deletion"),
    (r"\bbq\s+rm\b|\bbq\b.*--replace\b", "BigQuery deletion or overwrite"),
    (r"\bkafka-topics\b.*--delete\b|\bkafka-consumer-groups\b.*--reset-offsets\b", "Kafka deletion or offset reset"),
]

SECRET_PATH = re.compile(
    r"\.dbt/profiles\.yml|\.aws/credentials|\.pgpass\b|\.snowsql/config|\.snowflake/(connections|config)\.toml|"
    r"\.databrickscfg|application_default_credentials\.json|service[-_]?account[\w-]*\.json|"
    r"\.(p8|pem|pfx|p12)(?=$|[\s'\");|&])|\bid_(rsa|ed25519)(?!\.pub)|"
    r"(^|[\s/'\"=])\.env(\.(?!example|sample|template)\w+)?(?=$|[\s'\");|&])",
    re.I,
)
VIEWER = re.compile(
    r"\b(cat|bat|less|more|head|tail|grep|rg|sed|awk|cut|strings|xxd|od|base64|jq|yq|cp|scp|curl|echo|tee|source)\b"
)

KEY_TEXT = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----\s*[A-Za-z0-9+/=]{20}|\bAKIA[0-9A-Z]{16}\b|"
    r"hooks\.slack\.com/services/T\w+/B\w+/\w+|\bgh[pousr]_[A-Za-z0-9]{36}\b|\bdapi[0-9a-f]{32}\b"
)
MAYBE_KEY = re.compile(
    r"\b\w*(password|passwd|passphrase|secret|api_?key|access_?token)\w*[\"']?\s*[:=]\s*[\"'][^\"'{}$<>\s]{8,}[\"']",
    re.I,
)

WRITE_TO = (
    r"\b(insert\s+(into|overwrite)(\s+table)?|update|delete\s+from|merge\s+into|copy\s+into|truncate(\s+table)?|"
    r"(create(\s+or\s+replace)?|alter|drop|undrop)(\s+(transient|temporary|temp|external|dynamic|materialized))*"
    r"\s+(table|view|schema|database|stage|task|stream|pipe))"
    r"(\s+if\s+(not\s+)?exists)?\s+[\"`\[]?{name}(?![\w$])"
)


def decide(decision, reason):
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    sys.exit(0)


def load_config(root):
    try:
        data = json.loads((root / ".claude" / "data-guard.json").read_text())
    except FileNotFoundError:
        return [], []
    except (OSError, ValueError) as error:
        decide("ask", f"data-guard.json can't be read, so protected databases are unknown: {error}")
    return data.get("read_only", []), data.get("production", [])


def strings(value, keys=None, wanted=False):
    """Yield strings in a tool input. With keys, only those under a matching key."""
    if isinstance(value, str):
        if keys is None or wanted:
            yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from strings(item, keys, wanted or bool(keys and keys.search(key)))
    elif isinstance(value, list):
        for item in value:
            yield from strings(item, keys, wanted)


def referenced_files(command, cwd):
    """Return the text of .sql and .sh files that a command mentions."""
    found = []
    for name in re.findall(r"[\w./~@$-]+\.(?:sql|sh)\b", command):
        path = Path(os.path.expanduser(name.lstrip("@")))
        path = path if path.is_absolute() else cwd / path
        try:
            if path.is_file() and path.stat().st_size < 1_000_000:
                found.append(path.read_text(errors="ignore"))
        except OSError:
            continue
    return "\n".join(found)


def strip_comments(sql):
    return re.sub(r"/\*.*?\*/", " ", re.sub(r"(?m)(^|\s)--\s.*$", " ", sql), flags=re.S)


def check_sql(sql, read_only, production):
    for name in read_only:
        if re.search(WRITE_TO.replace("{name}", re.escape(name)), sql, FLAGS):
            decide("deny", f"{name} is listed as read-only in data-guard.json.")
    hits = [label for pattern, label in SQL_RULES if re.search(pattern, sql, FLAGS)]
    if hits:
        prod = [n for n in production if re.search(rf"(?<![\w$]){re.escape(n)}(?![\w$])", sql, re.I)]
        where = f" PRODUCTION: {', '.join(prod)}." if prod else ""
        decide("ask", f"Changes or deletes data: {', '.join(hits)}.{where} Check the target and the affected rows.")


def main():
    event = json.load(sys.stdin)
    tool, data = event.get("tool_name", ""), event.get("tool_input", {})
    cwd = Path(event.get("cwd") or ".")
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or cwd)

    if tool == "Read":
        if SECRET_PATH.search(data.get("file_path", "")):
            decide("deny", "This file holds credentials. Ask the user for the non-secret detail you need.")
        return

    if tool in ("Write", "Edit", "NotebookEdit"):
        text = "\n".join(data.get(k, "") or "" for k in ("content", "new_string", "new_source"))
        if KEY_TEXT.search(text):
            decide(
                "deny", "This would save a real-looking key in a file. Use an environment variable or secrets manager."
            )
        if MAYBE_KEY.search(text):
            decide("ask", "This looks like a hardcoded credential. Allow only if it is a dummy value.")
        return

    read_only, production = load_config(root)

    if tool.startswith("mcp__"):
        check_sql(
            strip_comments("\n".join(strings(data, re.compile(r"sql|query|statement|command", re.I)))),
            read_only,
            production,
        )
        return

    command = data.get("command", "")
    for part in re.split(r"[|;&\n]+", command):
        if VIEWER.search(part) and SECRET_PATH.search(part):
            decide("deny", "This command would expose a credentials file.")
    if re.search(r"\bsnow\s+dbt\s+deploy\b.*--force\b", command, FLAGS):
        decide("deny", "A forced deploy discards the deployed project's history. Deploy without --force.")
    hits = [label for pattern, label in COMMAND_RULES if re.search(pattern, command, re.I)]
    for name in production:
        if re.search(
            rf"\b(dbt\s+(run|build|seed|snapshot)|deploy)\b.*(?<![\w$]){re.escape(name)}(?![\w$])", command, FLAGS
        ):
            hits.append(f"production ({name})")
    if hits:
        decide("ask", f"Needs approval: {', '.join(dict.fromkeys(hits))}. Check the target environment.")
    if SQL_RUNNER.search(command):
        check_sql(strip_comments(command + "\n" + referenced_files(command, cwd)), read_only, production)


if __name__ == "__main__":
    main()
