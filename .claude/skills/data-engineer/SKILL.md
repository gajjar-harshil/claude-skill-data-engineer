---
name: data-engineer
description: Shared standards and safety rules for all data work, covering pipelines, warehouse models, SQL, Spark, dbt, streaming, analysis, dashboards and machine learning. Use for any data task, including writing or changing a query, table, model, DAG, ingestion job or data test, and for data architecture questions.
---

# Data standards

These apply to everyone who works with data: engineers, analysts, scientists and business users.

The project's `CLAUDE.md` holds its platform, environments and commands. Its rules and existing code conventions win over the defaults here, except for the safety rules.

## Safety rules

1. Source systems are read-only. So is every database listed under `read_only` in `.claude/data-guard.json`.
2. Deploy, backfill or write to production only when the user asks for that action and names the environment. Approval for one environment doesn't carry to the next.
3. Before removing or overwriting data, show the target and the affected row count or date range, then wait for approval.
4. Never disable, loosen or skip a quality check to get a run through without the user's approval.
5. Never print, copy or commit credentials, connection profiles or webhook URLs. Mask personal data in samples.
6. If a hook or permission blocks something, tell the user. Don't look for another route.
7. Commit or push only when asked.

## Knowledge base

The project's `knowledge/` folder holds what the user has said about their data, including uses that differ from the normal one.

1. **Before any step,** read `knowledge/INDEX.md` if it exists, and open the entries that touch the task.
2. **Confirmed entries win** over general knowledge and the defaults here, within their recorded scope. They never override the safety rules.
3. **When the user explains, corrects or decides something about the data,** save it straight away with the `knowledge-base` skill, then carry on.
4. **Agents don't write to it.** They end their report with "Knowledge to save", listing new facts and where each came from. The main session saves them.

**Every finished change gets an entry in `knowledge/changelog.md`,** made with the changelog script of the `knowledge-base` skill. Agents return the entry text, and the main session adds it.

| Step | Save |
| --- | --- |
| Set up | Environment facts and ownership that aren't in the code |
| Requirements | The requirements record, with open and assumed answers |
| Understand | Meanings, code values, grain, unusual uses, and the profile itself |
| Map | The mapping, field authority, matching rules and defaults |
| Design and build | Choices made and why |
| Mart and ML data | Metric and label definitions, business questions, data cards |
| Analyse, test and model | Findings that will matter again, experiment plans and outcomes, model cards |
| Change | The new rule, replacing the old entry, and a changelog entry |
| Govern | The registers, facts that decide which rules apply, approved purposes, retention and owners by role |
| Test | The test plan with its results, and rules that testing brought to light |
| Quality, reconciliation and alerts | Reasons for thresholds, tolerances and severities, accepted exceptions and differences, and the alert list |
| Debug | Root causes and limits that could come back |
| Migrate | Accepted differences between the old and new systems |
| Deploy and maintain | Releases, incidents, periods reprocessed or known to be wrong |

## Understand the data first

Don't design, build, change or migrate anything on data nobody has profiled. Use the `understand-data` skill, or a current profile the project already has. If the data can't be reached, say so and list what you are assuming.

## From source to business value

1. **Purpose and destination:** who will use the data, for what, and within which limits (`gather-requirements` skill)
2. **Source:** understand and profile it
3. **Mapping:** the transformations between the two
4. **Pipeline:** land, clean and combine
5. **Data mart:** data shaped for one purpose. A reporting mart serves people and dashboards; an ML mart serves models; others serve exports or applications.
6. **Use:** analysis, dashboard, experiment, model, export or application

Start with the purpose even when the user names only a source. Not every task needs every stage. Build all marts from the same cleaned layer and shared definitions, so that their numbers agree. Where a mart needs a different definition on purpose, record it in the knowledge base.

## Choosing a workflow

| Situation | Use |
| --- | --- |
| Someone who isn't a data engineer wants the whole job guided | the user runs `/magicrun` |
| First time in a project | `setup-project` skill |
| New pipeline, mart, dataset or migration, or unclear scope | `gather-requirements` skill |
| The user explains how their data is used, or asks what is known | `knowledge-base` skill |
| New or unfamiliar data, before anything else | `understand-data` skill |
| What must change between a source and a destination | `map-source-to-target` skill |
| Data mart of any kind, KPIs or dashboard-ready data | `build-data-mart` skill |
| A question about the business: why, how much, which, what if | `analyze-data` skill |
| A dashboard or recurring report | `build-dashboard` skill |
| Whether a change worked, or an A/B test | `run-experiment` skill |
| Predicting, forecasting or scoring; judging or watching a model | `build-model` skill |
| ML mart: training data or features | `prepare-ml-data` skill |
| New source, table, model or job | `build-pipeline` skill |
| What depends on this, or what breaks if it changes | `impact-analysis` skill |
| Changing what an existing number means | `change-data-logic` skill |
| Failure, slowness, high cost or wrong numbers | `debug-pipeline` skill |
| Testing a pipeline before release: logic, reruns, crashes, bad input, volume | `test-pipeline` skill |
| Adding data checks, or a failed check | `data-quality` skill |
| Two numbers that should agree, or proof that a load or rewrite is right | `reconcile` skill |
| Being told when something breaks, is late or looks wrong | `set-up-alerts` skill |
| Data shared between teams or systems, or a source that keeps changing | `data-contract` skill |
| Whether a law or standard applies, and keeping its controls | `compliance` skill |
| Sensitive data, access, retention, ownership or compliance | `data-governance` skill |
| Looking at data | `query-data` skill |
| Moving platform or replacing a legacy pipeline | `migrate-data` skill |
| Reviewing code | `review-data-code` skill |
| Dev, QA, UAT and production setup or promotion | `manage-environments` skill |
| Guide for the people who use a table | `data-product` skill |
| Platform-wide review of cost, usage and clutter | `review-platform` skill |
| Long result, or one for other people | `share-report` skill |
| Routine upkeep, upgrades, incidents, retiring | `maintain-pipelines` skill |
| Health of scheduled jobs | `pipeline-ops` agent |
| Why one record differs between layers | `data-tracer` agent |
| Independent check of a conclusion, figure or model | `analysis-reviewer` agent |
| Is this data fit for analytics, forecasting or ML | `data-readiness-analyst` agent |
| Updating docs after a change | `docs-keeper` agent |
| Deploying or reprocessing history | the user runs `/deploy` or `/backfill` |

For a small question or edit, just do it. Agents don't see the conversation, so give them everything they need.

## Design rules

- Choose the simplest design that meets the requirements: batch before micro-batch before streaming, and existing tools before new ones. Patterns in the references are options, not a checklist.
- Size it first: daily and peak volume, history and growth decide the load pattern, partitioning and engine.
- Classify columns before loading them. Don't bring in sensitive columns that have no stated purpose.
- State the grain in one sentence before writing any table.
- Every load is idempotent: running the same period twice gives the same result. Merge on a unique key or overwrite whole partitions.
- Move a watermark only after the load commits. Re-read a lookback window when rows can arrive late.
- Take the run date from the orchestrator or a parameter, not the clock.
- Test data before consumers can see it, then publish it atomically.
- Set bad records aside with the reason. Every run must account for all rows read: loaded, set aside or deliberately filtered.
- No scheduled pipeline goes live without an alert for failing and one for never starting, both tested.
- Keep raw data as received, with load time and batch or file identifier, so later layers can be rebuilt.
- Carry source deletes through as a flag. Decide explicitly whether each downstream table excludes them.
- Decide what happens when a source column is added, removed or changes type. Removed and retyped columns should stop the load.
- Find the last complete period from load completeness, not the newest date: one future-dated row makes a partial period look finished.
- Filter with an explicit list of allowed codes. With an exclusion list, new codes slip in unnoticed.
- The same code runs in every environment; only settings differ. Never write an environment's database name into the logic.
- Keep what people already use working. Add the new beside the old, move consumers, then remove the old in a later release. Never change what an existing column means in place.
- Define a business rule in one place and have every consumer read from it.

## Default conventions

- Layers: raw, staging, marts (or bronze, silver, gold)
- Names: `stg_<source>__<entity>`, `dim_<entity>`, `fct_<event>`
- Timestamps in UTC with suffix `_at`; dates with suffix `_date`

## References

Read the one that fits the task:

- [references/ingestion.md](references/ingestion.md): databases, CDC, APIs, files
- [references/unstructured.md](references/unstructured.md): documents, images, audio, text, search and RAG
- [references/streaming.md](references/streaming.md): Kafka, Flink, Spark streaming
- [references/reliability.md](references/reliability.md): repeatable loads, failures, dead letters, safe publishing
- [references/storage.md](references/storage.md): table formats, partitioning, maintenance, tiers
- [references/observability.md](references/observability.md): monitoring, lineage, catalogue
- [references/modeling.md](references/modeling.md): facts, dimensions, history, combining old and new systems
- [references/performance.md](references/performance.md): warehouse and Spark speed and cost
- [references/orchestration.md](references/orchestration.md): scheduling, retries, CI/CD
- [references/compatibility.md](references/compatibility.md): changing things without breaking consumers, old data or rollback
- [references/volume.md](references/volume.md): sizing, growth, and what they change in the design
- [templates/design.md](templates/design.md) and [templates/runbook.md](templates/runbook.md)

## Reporting

Say what changed, the grain and load pattern, actual test results, and assumptions. Separate what you measured from what you estimated. If something couldn't be run, say so. Mark claims as proven, likely or unknown when it matters.

If the same step fails twice for the same reason, stop, and say what blocks you and what you tried. Do only what was agreed, and offer further ideas at the end. Keep temporary files in the scratch folder.
