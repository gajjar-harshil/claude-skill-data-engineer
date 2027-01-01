---
name: understand-data
description: Explores and profiles structured data (tables, CSV), semi-structured data (JSON, XML, logs) and unstructured data (documents, images, audio, text) to establish what the data means, its grain, keys, relationships, code values, history and problems, before anything is built on it. Use first for any new source, unfamiliar table, file or folder of documents, or when the user asks to profile, explore, analyse or understand data.
---

# Understand the data first

Load the `data-engineer` skill first if it isn't loaded. Target: $ARGUMENTS

**Choose the path:** tables, CSV and flat JSON follow the steps below. For deeply nested data, documents, logs, free text, images, audio or video, read [unstructured.md](unstructured.md) and use it for steps 2 to 4. Many sources are both, such as invoices plus an invoice table: profile each, then check the link between them.

This comes before design. A profile shows what the data looks like; only documents, code and people can say what it means. You need both.

If a profile already exists, check that its date, row count and columns still hold, and redo only what has changed. For a small question, do only the steps that answer it. For several tables or a wide one, use the `data-profiler` agent, one per group of related tables.

## 1. Context
- Read `knowledge/INDEX.md` first. Don't ask again about anything already confirmed there.
- What decision or output is this data for? That decides which columns deserve attention.
- What real event creates a row, in which system, and when is a row changed or deleted?
- Read existing docs, models, source definitions and the code that loads or uses the data.

## 2. Structure
List the tables, columns, types, size in rows and bytes, rows per day and partitioning from the catalogue before scanning anything. Note the average row size, the busiest day, growth and the largest keys, which the sizing estimate needs.

## 3. Profile
For tables, generate the SQL, then run it with the `query-data` skill:

```bash
P="${CLAUDE_SKILL_DIR}/scripts/profile_sql.py"
python3 "$P" columns  --dialect snowflake --table db.raw.orders --columns "id:number,status:text,ordered_at:date" > columns.sql
python3 "$P" key      --dialect snowflake --table db.raw.orders --key id
python3 "$P" values   --dialect snowflake --table db.raw.orders --column status
python3 "$P" periods  --dialect snowflake --table db.raw.orders --date ordered_at
python3 "$P" relation --dialect snowflake --table db.raw.orders --key customer_id --parent db.raw.customers --parent-key id
```

- Dialects: `postgres` (also Redshift), `snowflake`, `bigquery`, `duckdb`, `spark`. With dbt, use the dialect of the warehouse behind it.
- On a large table, add `--where` with a recent partition range, and `--approx` for distinct counts. Say that the result covers only that range. Check keys and history over the full table if the cost is acceptable.
- Put personal columns in `--mask` so their values are never shown.
- Write temporary SQL to the scratch folder, not the project.

For CSV, TSV, JSON or JSON Lines files (nested objects become `parent.child` columns):

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/profile_file.py" data.csv --key order_id
```

For Parquet, query the file with DuckDB. If a path above isn't filled in, look under `.claude/skills/understand-data/` in the project, your home folder or the plugin's folder.

## 4. Interpret
Answer each from evidence:

| Question | Look for |
| --- | --- |
| What is one row? | The smallest set of columns that is unique. Uniqueness today may be luck, so confirm it against the process. |
| Duplicates? | Exact copies, versions of one record, or a missing key column: each needs a different fix |
| What does empty mean? | Null, blank, `0`, `N/A`, `1900-01-01` and `9999-12-31` can all mean "missing" |
| What do codes mean? | Values missing from the reference list, and rare or recently added ones |
| Which countries? | Country, currency, phone and address formats, which decide the rules that apply |
| Which date is which? | Created, ordered, shipped, posted, loaded; time zone; future dates |
| Is history complete? | Missing periods, sudden jumps, a partial latest period |
| Do joins work? | Unmatched keys, more than one parent, different formats such as leading zeros or case |
| Are numbers sane? | Negatives, zeros, extremes, mixed units or currencies, totals that don't equal their parts |
| How does it change? | Late rows, edits to old rows, hard or soft deletes |

Look at a few whole records too, both typical and odd, with personal data masked. Follow one through its life.

Check important totals against something the user trusts, such as an existing report.

## 5. Record and confirm
1. Write the result with [template.md](template.md), in `knowledge/profiles/<name>.md`.
2. Mark every meaning as **confirmed** (by a document, code or person) or **assumed**. Never guess what a code means. Save each confirmed meaning, and any use that differs from the normal one, with the `knowledge-base` skill.
3. If others will read the profile, make a page with the `share-report` skill. Give the user the grain, the three to five findings that matter most, and the questions only they can answer. Always ask whether they use this data differently from its usual meaning.
4. Suggest a classification for each column, for the `data-governance` skill.
5. Turn findings into proposed quality rules and handling decisions.

Next, use the `map-source-to-target` skill to plan the transformations. Don't clean or fix anything in this step. If you can't reach the data, say so, give the user the SQL to run, and treat everything as assumed.
