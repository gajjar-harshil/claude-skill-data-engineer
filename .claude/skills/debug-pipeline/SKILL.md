---
name: debug-pipeline
description: Finds and fixes the root cause of a failed data job, a slow or expensive query or Spark job, late data, or wrong, missing or duplicate data. Use when a pipeline, DAG, stream or dbt run breaks, costs too much, or a table's numbers look wrong.
---

# Debug a pipeline

Load the `data-engineer` skill first if it isn't loaded. Problem: $ARGUMENTS

1. Pin down expected versus actual behaviour, when it started, and what changed around then: code, source schema, volume, permissions or configuration. Check `knowledge/changelog.md` and `knowledge/releases.csv` for recent changes. If it fails in only one environment, compare settings, data and versions with one that works.
2. If people are using wrong data now, say so first and suggest how to contain it, such as pausing publication. Let the user decide.
3. Investigate. For long logs or several layers use the `pipeline-debugger` agent. For one wrong record use the `data-tracer` agent. Otherwise:
   - **Failure:** find the first step that failed, not the last error printed.
   - **Wrong numbers:** compare counts, key uniqueness and totals layer by layer until they diverge. Check join fan-out early.
   - **Missing or late data:** check whether the job ran, whether the source had the data, then filters and watermarks.
   - **Slow or costly:** follow [the performance guide](../data-engineer/references/performance.md).
4. State the root cause with its evidence. If it isn't proven, call it a hypothesis and name the check that would settle it.
5. Fix the cause, not the symptom, and add a test that would have caught it, following the `test-pipeline` skill.
6. Check whether other tables or jobs have the same weakness.
7. For an incident that affected consumers, fill in the incident template of the `maintain-pipelines` skill.
8. Say which periods and downstream tables hold wrong data. If history needs reprocessing, recommend `/backfill`; don't start one.

## Knowledge
Check `knowledge/INDEX.md` first for known issues and deliberate rules. Save a root cause that could return with the `knowledge-base` skill.
