---
name: backfill
description: Plans and runs a controlled backfill or reprocessing of historical data.
argument-hint: <pipeline> <start-date> <end-date>
disable-model-invocation: true
---

# Backfill

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

1. Confirm the pipeline, environment and date range, and whether the end date is inclusive.
2. Read the code and confirm that rerunning a period is idempotent. If it isn't, stop and propose a fix first.
3. Check that source data still exists for the whole range, and what downstream tables and schedules are affected.
4. Show a plan: target, range, batch size, estimated rows and cost where available, rollback method and validation queries. Wait for approval.
5. Record the current row counts and key totals, and make the agreed rollback possible.
6. Run one period and validate it with the `reconcile` skill. Continue in batches only if it passes. Stop at the first failure.
7. Report before and after counts, the periods completed and any that remain.

## Knowledge
Check `knowledge/INDEX.md` for rules that changed during the period. Record which periods were reprocessed, why, and the effect on numbers in the changelog of the `knowledge-base` skill, as type `data`.
