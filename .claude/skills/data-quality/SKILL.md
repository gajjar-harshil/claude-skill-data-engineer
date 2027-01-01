---
name: data-quality
description: Adds, changes and investigates data quality rules and publish gates, and says whether a table can be used today. Use when the user asks for data tests or checks, or when a check has failed.
---

# Data quality

These rules check the data on every run. To test the pipeline's own behaviour before release, use the `test-pipeline` skill.

Load the `data-engineer` skill first if it isn't loaded. Use the project's existing test tool.

Base rules on a profile, not on guesses. If there isn't a current one, use the `understand-data` skill first.

## Which rules a table needs
| Kind | Check |
| --- | --- |
| Key | Unique and not null at the stated grain |
| Relationship | Foreign keys resolve |
| Values | Known codes, valid ranges, valid combinations |
| Freshness | New data arrived on time; no dates in the future |
| Volume | Row count within a normal range for that weekday or period |
| Completeness | No missing periods; the newest period is complete |
| Reconciliation | Counts and totals match the source |
| Business | Each rule the user stated |

## Writing a rule
- Give it a stable ID, a plain description, an owner and a severity.
- **Error** stops publishing: use it when wrong data would do more harm than late data. **Warn** reports only. Start uncertain thresholds as warnings, and set them from history.
- Agree what happens to bad data: stop the batch, move the bad rows to a quarantine table with the reason, or continue with a warning. With quarantine, stop anyway above an agreed share, alert on what was set aside, and define how it is reprocessed.
- Write it to return the failing rows, not just a count.
- Prove it works by making it fail once on bad sample data, as described in the [test data guide](../test-pipeline/test-data.md).
- Keep results over time, so a slow decline is visible.

## Publish gate
Build a candidate, test it, then publish it only if no error rule failed. The reliability guide of the `data-engineer` skill shows how on each platform. Consumers keep the last good version when it fails, so also alert that the data is now old.

## Reconciliation
Use the `reconcile` skill, both for two numbers that disagree and for a regular check against the source. Route failures with the `set-up-alerts` skill.

## Can this table be used today?
Give each table one verdict, with the reason and the time of the data:
- `SAFE`: fresh, and every error rule passed
- `CARE`: usable with a stated limit, such as one late region
- `STOP`: wrong, or too old for its purpose

Also report checks that always warn, and checks that have never failed: test those with bad data.

## When a check fails
1. Look at the failing rows, when it began and whether volume also changed.
2. Decide whether the data, the pipeline or the rule is wrong.
3. Fix the cause. Changing the rule or its severity needs the user's approval and a recorded reason.
4. Say what has already been published and who may have used it.

## Knowledge
Check `knowledge/INDEX.md` before calling data wrong, since an odd value may be a known exception. Save accepted exceptions and the reasons for thresholds with the `knowledge-base` skill.
