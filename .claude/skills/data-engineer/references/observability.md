# Observability and lineage

## Five things to watch
| Signal | Measure | Typical alert |
| --- | --- | --- |
| Freshness | Time since the newest complete data | Later than promised |
| Volume | Rows and bytes per load | Outside the normal range for that weekday |
| Schema | Columns and types compared with the contract | Any breaking change |
| Quality | Share of rules passed, rejected rows, distribution shifts | An error rule fails |
| Lineage | Upstream and downstream tables and jobs | Used to find cause and impact |

Also track run time, retries, queueing and cost.

## Promises
Agree a few objectives with consumers, such as "ready by 07:00 on 99% of working days". Measure them from the consumer's side, and report them. When they are missed repeatedly, fix reliability before adding features.

## Every run records
Run ID, pipeline and code version, period, start and end, rows read, written, rejected and filtered, watermark before and after, and status. Put the run ID in the tables it writes and in its logs, so a row can be traced to its run.

## Lineage
- Use what the tools already produce: dbt's manifest, the warehouse's access history, the catalogue.
- With several tools, emit OpenLineage events from the orchestrator, Spark and dbt to one catalogue. Use consistent dataset names, or the graph won't join up.
- Column-level lineage is most useful for sensitive columns and key metrics. Coverage varies by tool, so note what isn't captured, such as Python transformations or spreadsheets.
- Use it: list what is affected before a change and during an incident.

## Catalogue
Load technical metadata automatically. People add only what tools can't know: meaning, owner, class and intended use. Keep descriptions in code and publish them from there. For a few dozen tables, generated dbt docs or the warehouse's own catalogue is enough; a separate platform has to be run and maintained.

## Alerts
Use the `set-up-alerts` skill for what to alert on, thresholds, routing and testing.
