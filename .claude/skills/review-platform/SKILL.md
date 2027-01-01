---
name: review-platform
description: Reviews a whole data platform for cost, usage, unused tables and code, slow queries, missing checks and duplicated logic, and ranks improvements. Use for a monthly or quarterly review, a cost review, when bills rise, or when the platform feels slow or cluttered. Proposes only.
---

# Review the platform

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS (default: the last month; 90 days or more for unused data)

Change nothing: no table, job or setting. Use the `query-data` skill for usage and billing views. If access to these is missing, say which view or role is needed instead of estimating.

| Area | Find |
| --- | --- |
| **Cost** | Ten most expensive jobs, and what each delivers; cost per run against the last period; idle compute; days with spikes, and the change behind them |
| **Storage** | Largest tables, growth, old snapshots, copies |
| **Usage** | Most and least used tables; slowest and most frequent queries; data scanned compared with data returned |
| **Unused** | Tables and columns nobody read. Check month-end, quarter-end and year-end jobs, legal retention and lineage before calling anything unused. |
| **Code** | The same rule written twice, dead models, very long files, `SELECT *` in shared layers |
| **Quality** | Tables people rely on without checks; checks that always warn; checks that have never failed and so may not work |
| **Operations** | Jobs without an owner, alert or runbook; frequent retries; late data |

Separate the platform's own system queries and automated scans from real use. Costs in billing data may arrive a day or more late.

## Report
Use the `share-report` skill. For each proposal give the evidence, yearly saving or benefit, effort, risk, and how to undo it. Mark each saving as measured or estimated, and show the calculation. Order by benefit against effort and risk, and put at most ten in front of the user.

Compare with the previous review: what was done, and what it really saved.

Carry out approved items with the `change-data-logic` skill, or the `maintain-pipelines` skill for retiring.

## Knowledge
Check `knowledge/INDEX.md` for accepted exceptions first. Save decisions, including proposals that were declined and why, so they aren't raised again each month.
