# Data volume

Size the work before choosing tools or a load pattern. Measure from the catalogue or a sample; ask the user only about peaks and growth.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/estimate_volume.py" --rows-per-day 2000000 --row-bytes 400 \
  --history-days 1095 --growth 30 --peak 4 --runs-per-day 24 --window-minutes 20 --rate-mb 25
```

If that path isn't filled in, look under `.claude/skills/data-engineer/scripts/` in the project, your home folder or the plugin's folder.

- `--row-bytes`: uncompressed average from a sample: bytes divided by rows
- `--peak`: the busiest day compared with a normal one, such as month end or a sale
- `--rate-mb`: speed measured on a test load. Without it, no load times are given. Don't invent one.

## What volume changes
| Total after 3 years, compressed | Usually enough |
| --- | --- |
| Under about 10 GB | Full refresh, one machine or plain warehouse SQL, no partitioning |
| About 10 GB to 1 TB | Incremental loads, partitioning by date, warehouse SQL |
| Above about 1 TB | Incremental throughout, clustering, distributed processing for heavy work, summary tables, storage tiers |

These are starting points, not limits. A simple design that fits beats a large one built for growth that may never come. State the size at which it would need to change.

## Look beyond the total
- **Peak, not average:** the load must finish on the busiest day.
- **Backfill:** history is often hundreds of times a daily load. Plan batches, source limits and cost separately.
- **Catching up:** after an outage, the pipeline must process the backlog faster than new data arrives.
- **Skew:** one customer or key with much of the data breaks even work sharing. Check the largest keys.
- **Width:** many or very long columns cost more than many rows. Select only what is needed.
- **Multiplication:** joins, exploded lists, snapshots and history tables can far exceed the source. Estimate the output too.
- **File count:** many tiny files slow reads. Aim for roughly 100 MB to 1 GB each.
- **Unstructured data:** count items, pages or minutes as well as bytes, since extraction is priced and limited by those.
- **Readers:** scans by users and dashboards often cost more than the load.

## Prove it
Before production, test with a full-size period or the peak. Synthetic data must copy the real key skew. Record time, bytes scanned and cost, and compare them with the estimate. Afterwards, alert on unusual volume in both directions.
