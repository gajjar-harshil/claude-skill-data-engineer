---
name: reconcile
description: Proves that two sides of the same data agree, such as source and target, two layers, a report and a mart, or old and new code, and explains every difference. Use when totals don't match, when a load, backfill, migration or rewrite must be proven correct, or to set up a regular reconciliation check.
---

# Reconcile

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

Change neither side. Look in `knowledge/INDEX.md` first: a difference may already be accepted.

## Where to reconcile
| Point | Compare | When |
| --- | --- | --- |
| Source to raw | Rows, totals and keys for the same extraction window | Every load |
| Within a run | Read = loaded + set aside + deliberately filtered | Every run |
| Layer to layer | Rows and totals, allowing for the stated grain change | Every run, before publishing |
| Mart to a trusted report | Headline figures by period | Daily, and at period close |
| Source deletes | Keys still in the target but gone from the source | Weekly, as incremental loads miss them |
| Incremental against full rebuild | The same period built both ways, in dev | Monthly, as incremental tables drift |
| Before and after a rewrite, backfill or migration | Everything below, on the same input | Each change |

## 1. Agree the terms first
Write down both sides, the scope, the trusted side, the tolerance with its reason, the owner, and what a failure does: block publishing or warn. Set the tolerance before seeing the result. Counts and keys normally need zero. Money needs zero or a rounding limit, never a wide percentage.

Make the sides comparable:
- Same period, filters, time zone, currency, unit and treatment of deleted rows
- Same moment. If the source keeps changing, stop at a cut-off both sides have passed, or compare only closed periods.
- A date filter drops rows with an empty date on both sides. Count those separately.
- Check that the period holds data. Zero rows matching zero rows proves nothing.

## 2. Compare, cheapest first
Stop at the first step that fails and explain it before going on.

1. **Totals:** rows and sums, overall, then by day or category. Equal totals can hide differences that cancel out.
2. **Keys:** missing on each side, repeated, or empty.
3. **Values:** rows that share a key but differ in a column. Empty against filled counts as different.

For two tables on one connection, generate each query and run it with the `query-data` skill:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/reconcile.py sql totals --a <table> --b <table> --sum amount --slice order_date --where "<period>"
```

The other steps are `keys`, `rows` (lists the missing keys) and `values`; `--help` shows their options. Repeated keys multiply matches, so fix those before trusting `values`. On large tables limit it to the slices that failed.

For two different systems, run the same summary on each, save both as CSV in the scratch folder, and run `reconcile.py compare a.csv b.csv --key <column>`. Write dates and numbers the same way in both queries. Don't compare hashes from different engines: they format values differently. Don't export personal columns; compare counts and totals instead.

## 3. Explain
Follow [explain.md](explain.md) until nothing is left or only the agreed tolerance is.

## 4. Report
- `PASS`: every step ran, and all differences are within the tolerance
- `FAIL`: something is outside it, with the cause or "unexplained"
- `NOT CHECKED`: a side was empty, unreachable or only partly compared

State the exact period and steps covered. A match on seven days isn't a match on the table. Never widen a tolerance to make a check pass without the user's approval.

## 5. Make it regular
Build the check in the project's own test or job tool, after the load and before publishing. Keep each result (`--log` does this for the script) so that slow drift shows, and alert on failure **and** on a check that didn't run, with the `set-up-alerts` skill.

## Knowledge
Save the trusted side, tolerances and accepted differences, each with its reason and an end date if temporary, with the `knowledge-base` skill.
