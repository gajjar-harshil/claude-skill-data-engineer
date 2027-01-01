# Ingestion

## Choosing a method
| Source | Prefer | Watch for |
| --- | --- | --- |
| Database with log access | CDC | Snapshot-to-stream handover, log retention, schema changes |
| Database without it | Incremental on an update timestamp | Hard deletes are invisible; rows committed late are missed |
| Small table | Full snapshot | Partial extracts that look like mass deletes |
| API | Incremental by cursor | Rate limits, page drift, changing history |
| Files | Load each file once, tracked by name and checksum | Files still being written, resent files, encoding |

## Databases
- Overlap the watermark window and deduplicate: a long transaction can commit with an older timestamp.
- Compare keys periodically to catch hard deletes and missed rows.
- Extract from a replica when one exists, with bounded parallelism.

## CDC
- Order by log position, not timestamp, and keep the last change per key.
- Handle an update that changes the primary key as a delete plus an insert.

## APIs
- Prefer cursor pagination. With offsets, rows shift between pages while you read.
- Retry 429 and 5xx with exponential backoff and jitter, and honour `Retry-After`. Don't retry other 4xx.
- Store the raw response before parsing it.

## Files
- Wait for a completion marker or a stable size.
- Set the schema explicitly; inference changes between files. Keep identifiers as text so leading zeros survive.
- Quarantine bad rows with a reason and fail above an agreed threshold.

## Always
Compare extracted and loaded counts, and treat an unexpectedly empty extract as a failure, not as "all rows deleted".
