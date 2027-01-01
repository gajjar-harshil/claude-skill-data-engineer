# Reliability

## Loads that can be repeated
| Situation | Pattern |
| --- | --- |
| Whole periods are reloaded | Overwrite that partition atomically |
| Rows change after arrival | Merge on the business key, and let only a newer version replace a row |
| Immutable events | Insert where the event ID isn't already present |
| The target can't update | Append, then expose a deduplicated view |

- Partition by a business date, and record the load time separately. A late row belongs to its business date, so reload every period that the late rows touch.
- A merge needs one source row per key. Deduplicate first with a deterministic tie-breaker.
- "Same result" covers business columns. Load times and run IDs may differ, so leave them out of comparisons.
- Calls to outside systems can't be rolled back. Send an idempotency key, or record what was sent.

## Sort failures before handling them
| Failure | Examples | Action |
| --- | --- | --- |
| Temporary | Timeout, 429, 5xx, lock | Retry with backoff, jitter and a limit |
| Bad record | Doesn't parse, breaks the contract | Dead-letter it and continue |
| Everything is bad | Schema changed, most rows rejected | Stop. Don't dead-letter the whole batch. |
| Configuration | Sign-in, permission, missing table | Stop and alert; retrying won't help |

## Dead-letter records
Store the original payload unchanged, with: pipeline, run ID, source and position (offset, or file and line), time, error type and message, contract version, attempts, and status (`new`, `replayed`, `discarded`).

- Alert on the share rejected and the age of the oldest record, not only the count.
- Replay through the normal pipeline once the cause is fixed. Because loads are idempotent, a repeat is harmless. Watch for a replayed old version overwriting a newer one.
- Discarding needs a reason and an owner.
- It contains the same sensitive data as the source, so it needs the same access and retention.
- Reconcile every run: read = loaded + dead-lettered + deliberately filtered. The `reconcile` skill covers the comparison with the source.

## Write, audit, publish
Write where consumers can't see it, test there, then publish in one atomic step.

| Platform | Publish step |
| --- | --- |
| Iceberg | Write to a branch, then fast-forward the main branch |
| Delta Lake | Test a staging table, then replace the affected partitions in one transaction |
| Snowflake | Test a staging table or clone, then swap the tables |
| BigQuery | Test a staging table, then copy it over the target or its partition |
| Postgres | Load, test and rename in one transaction |
| Any | Point a view at the new version |

- dbt normally runs tests **after** a model is built, so a failing test doesn't stop bad data going live. Build a candidate first and publish it from a later step.
- Publishing several tables together is usually not atomic. Publish dependents last, or switch views together.
- Check that grants, policies and streams survive a swap on your platform.
- Exact syntax depends on the version, so confirm it in the documentation.
