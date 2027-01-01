# Performance and cost

Measure first: query plan or profile, bytes scanned, rows per step, run history. Change one thing, then measure again with the result cache off, and prove the results are identical with the `reconcile` skill. Faster but unproven is not done.

## Warehouse SQL
| Sign | Likely cause | Fix |
| --- | --- | --- |
| Most partitions scanned | No partition filter, or a function wrapped around the column | Filter the bare column |
| Rows multiply at a join | Duplicate keys | Deduplicate before joining; don't hide it with DISTINCT |
| Spill to disk | Large sort or window | Reduce rows and columns first, then consider size |
| Slow only at busy times | Queueing | Move schedules or separate workloads |
| Incremental model as slow as a full one | Target scanned in full during the merge | Add a partition predicate on the target |

## Spark
- **A few slow tasks:** skew. Check for null or default keys first, then adaptive execution, then salting.
- **Large shuffle:** broadcast the small side, filter and select earlier, reuse partitioning.
- **Out of memory on the driver:** `collect`, `toPandas` or an oversized broadcast.
- **Slow reads:** many small files. Compact them.
- **Python UDFs:** replace with built-in functions, or a vectorised UDF.
- Cache only what is reused, and release it.

## Cost
- Rank jobs by cost per month, not per run.
- On warehouses billed by running time, line up schedules so jobs share one active window, and set a short auto-suspend.
- Ask whether the refresh rate matches how often anyone uses the output.
- Find tables nobody reads, and expire old snapshots and temporary data.
