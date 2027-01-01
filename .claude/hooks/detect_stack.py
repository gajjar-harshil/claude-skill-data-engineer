#!/usr/bin/env python3
"""SessionStart hook: tell Claude which data tools this project uses and what is known about its data.

Prints nothing when the folder has neither data tooling nor a knowledge base. Reads file names and
dependency files only, never credentials.
"""

import json
import os
import re
from pathlib import Path

SKIP = {
    ".git",
    ".claude",
    "node_modules",
    "venv",
    ".venv",
    "target",
    "dbt_packages",
    "dist",
    "build",
    "__pycache__",
    "site-packages",
    ".terraform",
    "logs",
}
MARKERS = {
    "dbt_project.yml": "dbt",
    "databricks.yml": "Databricks bundle",
    "snowflake.yml": "Snowflake CLI project",
    "airflow.cfg": "Airflow",
    "prefect.yaml": "Prefect",
    "dagster.yaml": "Dagster",
    "great_expectations.yml": "Great Expectations",
    "meltano.yml": "Meltano",
    "docker-compose.yml": "Docker Compose",
    "sqlmesh.yaml": "SQLMesh",
}
PACKAGES = {
    "apache-airflow": "Airflow",
    "dagster": "Dagster",
    "prefect": "Prefect",
    "pyspark": "PySpark",
    "delta-spark": "Delta Lake",
    "pyiceberg": "Iceberg",
    "dbt-snowflake": "dbt on Snowflake",
    "dbt-bigquery": "dbt on BigQuery",
    "dbt-redshift": "dbt on Redshift",
    "dbt-databricks": "dbt on Databricks",
    "dbt-postgres": "dbt on Postgres",
    "great-expectations": "Great Expectations",
    "soda-core": "Soda",
    "apache-beam": "Beam",
    "apache-flink": "Flink",
    "confluent-kafka": "Kafka",
    "kafka-python": "Kafka",
    "dlt": "dlt",
    "polars": "Polars",
    "pandas": "pandas",
    "duckdb": "DuckDB",
    "snowflake-connector-python": "Snowflake",
    "google-cloud-bigquery": "BigQuery",
    "sqlmesh": "SQLMesh",
}


def knowledge(root):
    """Return the knowledge index, cut to a size that is cheap to load in every session."""
    index = root / "knowledge" / "INDEX.md"
    lines = [
        "When the user explains, corrects or decides something about their data, or uses it differently from its usual "
        "meaning, save it at once with the knowledge-base skill."
    ]
    if index.is_file():
        entries = [line for line in index.read_text(errors="ignore").splitlines() if line.startswith("- ")]
        shown, size = [], 0
        for line in entries:
            size += len(line)
            if size > 6000:
                break
            shown.append(line)
        lines.append(
            "Recorded project knowledge (facts about the data; confirmed ones beat general assumptions within their scope):"
        )
        lines += shown
        if len(shown) < len(entries):
            lines.append(f"... {len(entries) - len(shown)} more in knowledge/INDEX.md. Read it before data work.")
    return lines


def main():
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".").resolve()
    if root == Path.home():
        return
    found, seen = {}, 0
    for folder, folders, files in os.walk(root):
        here = Path(folder)
        depth = len(here.relative_to(root).parts)
        folders[:] = [] if depth >= 4 else [d for d in folders if d not in SKIP]
        for name in files:
            seen += 1
            place = str(here.relative_to(root) / name)
            if name in MARKERS:
                found.setdefault(MARKERS[name], place)
            elif name.endswith(".tf"):
                found.setdefault("Terraform", place)
            elif re.fullmatch(r"requirements.*\.txt|pyproject\.toml", name):
                text = (here / name).read_text(errors="ignore")[:200_000].lower().replace("_", "-")
                for package, label in PACKAGES.items():
                    if re.search(rf"(?<![\w-]){package}(?![\w-])", text):
                        found.setdefault(label, place)
        if seen > 5000:
            break
    if not found and not (root / "knowledge" / "INDEX.md").is_file():
        return
    tools = "; ".join(f"{k} ({v})" for k, v in found.items()) or "none"
    lines = [f"Data tools detected in this project: {tools}"]
    guard = root / ".claude" / "data-guard.json"
    if guard.is_file():
        try:
            data = json.loads(guard.read_text())
            lines.append(
                f"Read-only databases: {', '.join(data.get('read_only', [])) or 'none listed'}. "
                f"Production names: {', '.join(data.get('production', [])) or 'none listed'}."
            )
        except ValueError:
            lines.append(".claude/data-guard.json is not valid JSON and needs fixing.")
    else:
        lines.append(
            "No .claude/data-guard.json: protected databases are unknown. Suggest /setup-project before any write."
        )
    try:
        places = json.loads((root / "knowledge/compliance/facts.json").read_text()).get("countries") or {}
        known = "; ".join(f"{place}: {', '.join(codes)}" for place, codes in places.items() if codes)
    except (OSError, ValueError, AttributeError, TypeError):
        known = ""
    lines.append(
        f"Countries: {known}."
        if known
        else "Countries of this project aren't recorded. Ask with the compliance skill before designing with personal or regulated data."
    )
    print("\n".join(lines + knowledge(root)))


if __name__ == "__main__":
    main()
