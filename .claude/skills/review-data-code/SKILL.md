---
name: review-data-code
description: Reviews SQL, dbt, Spark, ingestion, streaming and DAG code for correctness, rerun safety, performance and data exposure. Use when the user asks for a review of data code, a model or a pipeline diff, or wants a check before deploying.
---

# Review data code

Load the `data-engineer` skill first if it isn't loaded. Target: $ARGUMENTS (if empty, the uncommitted changes, or ask if there are none)

1. Give the `data-reviewer` agent the file paths, the diff if there is one, and what the code is meant to do. It can't run git itself.
If `knowledge/compliance/register.csv` exists, also run the code check of the `compliance` skill and include its register and review checklist.
2. Check each finding against the code and drop any that don't hold.
3. If the author declines a finding, keep it in the report as declined, with the reason.
4. Report the rest, most serious first, each with its location, the input that triggers it and a fix. Say plainly if nothing was found.

Don't change code unless the user asked for fixes.

## Knowledge
Give the reviewer the relevant entries from `knowledge/INDEX.md`, so that deliberate exceptions aren't reported as bugs and broken rules are.
