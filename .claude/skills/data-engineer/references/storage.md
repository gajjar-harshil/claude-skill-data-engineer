# Storage and table formats

## Format
- **Already in a warehouse with one engine:** native tables are the simplest choice.
- **Files in object storage that change or have several writers:** use an open table format, for atomic commits, schema changes and time travel. Choose Iceberg or Delta Lake by which one your engines read **and** write well, not by feature lists.
- **Plain Parquet:** fine for immutable exports and archives.
- Each table has one catalogue and one clear owner for writes.

## Layout
- Small tables need no partitions. Use the sizing in [volume.md](volume.md).
- Partition on what queries filter by, usually a date. Don't partition by a value with very many members, such as customer or tenant; cluster or bucket by it.
- **Iceberg:** hidden partitioning lets queries filter the original column. Changing the partition scheme affects new data only; old files keep the old layout until rewritten.
- **Delta Lake:** liquid clustering replaces partitioning and Z-ordering on a table, and clustering columns can be changed later. Check that every reader supports it.
- **Snowflake, BigQuery:** add clustering only when large tables are scanned too widely, and watch its cost.

## Maintenance
Schedule it, or the table slows down and grows:
- Compact small files, recent partitions first
- Expire old snapshots and remove orphan or unreferenced files
- Refresh statistics where the engine needs it

Cleaning up snapshots ends time travel to them and can break slow readers. Keep them longer than the longest query, the streaming restart time and the agreed recovery window. Get approval before the first run.

Time travel isn't a backup: it is lost with the table or the account.

## Tiers
| Tier | Holds | Layout |
| --- | --- | --- |
| Hot | Recent data, loaded often | By day or hour |
| Warm | Analysis history | Compacted, by month, clustered on common filters |
| Cold | Kept for audit | Large merged files, with the schema stored beside them |

Check retrieval time, retrieval fees and minimum storage periods before moving data to a cold tier. Never let a storage rule move or delete individual files of a live table format; use the format's own commands. Deletion requests must still reach cold data.
