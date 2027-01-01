---
name: query-data
description: Runs read-only SQL for exploring, profiling or checking data on Postgres, Snowflake, BigQuery, DuckDB or any dbt target. Use when the user asks what is in a table, wants counts or samples, or a task needs evidence from real data.
---

# Query data

Use the bundled script. It refuses anything that isn't a single read-only statement and uses sign-ins already set up, so never ask for or print credentials.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/run_query.py" --engine dbt --connection dev "select count(*) from {{ ref('orders') }}"
```

If that path isn't filled in, the script is at `.claude/skills/query-data/scripts/run_query.py` in the project, your home folder or the plugin's folder.

- `--engine`: `psql`, `snow`, `bq`, `dbt` or `duckdb`. For another warehouse, use `dbt` if the project has it, or that platform's own client with the same limits.
- `--connection`: a connection, service, project, target or file name. Never a URL containing a password.
- `--file`: read the SQL from a file. `--dry-run`: check it without running.

## Rules
- Say which environment you are querying. Prefer dev; reading production is fine only if the project allows it.
- Before querying a large table, check its size and filter on the partition column. `LIMIT` often doesn't reduce the scan.
- Select named columns. Leave out or mask personal data.
- Report the query's filters and period with every number, so that someone can repeat it.
- The script is a safety net. Recommend a read-only role if the sign-in can write.

## Profiling
To learn what a table contains, use the `understand-data` skill, which generates the SQL.

The script may refuse a column named after an SQL command, such as `load`. Put that name in the warehouse's identifier quotes.

## Knowledge
Check `knowledge/INDEX.md` for the meaning of the columns you use, and say when an entry shaped the query.
