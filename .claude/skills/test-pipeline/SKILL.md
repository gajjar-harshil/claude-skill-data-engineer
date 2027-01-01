---
name: test-pipeline
description: Plans, writes and runs tests of a data pipeline's behaviour, from unit tests of the logic to reruns, crashes, bad input, late data, peak volume, alerts and rollback, and records what passed on which version. Use when a pipeline is built or changed, before a release, or when asked how to test a pipeline, DAG, dbt model or Spark job.
---

# Test a pipeline

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

Pipeline tests ask whether the **code** behaves, using made-up input, before release. Data checks ask whether today's **data** is right, on every run; the `data-quality` skill covers those. A pipeline needs both.

## 1. Make the plan
List what applies, then create the plan:

```bash
mkdir -p knowledge/tests
python3 ${CLAUDE_SKILL_DIR}/scripts/test_plan.py new --traits incremental,files > knowledge/tests/<pipeline>.csv
```

`--help` lists the traits. Add a row for each business rule and for each past incident. For a test that truly doesn't apply, write `not needed` with the reason; don't delete it. For a small change, rerun the tests it could affect and the `rerun`, `rules` and `reconcile` ones, and ask the user before carrying over older results.

## 2. Write them, cheapest first
| Level | Tests | Runs on |
| --- | --- | --- |
| Unit | One rule or function | A few made-up rows, in seconds, on every change |
| Component | One step with its real engine, and joins | Small files or tables, on every change |
| End to end | The whole pipeline, source to published table | A temporary schema in dev or QA |
| Operations | Volume, schedule, access, alerts, rollback | An environment like production |
| Business | Known cases and figures | UAT, by the business role |

- Use the project's test tool. Otherwise: dbt unit tests for models, `pytest` for Python and Spark with a local session, the orchestrator's own loader to prove every DAG imports without errors or cycles.
- Follow [test-data.md](test-data.md). Write the expected result before running the code.
- Pass the run date in. A test that reads the clock fails on another day.
- Test on the real engine where SQL behaviour matters. A local substitute treats nulls, types and time zones differently.
- Replace outside systems with recorded or simulated responses, and check the recording against the contract.
- Each test makes and removes its own data, and works alone and in any order.

## 3. Cause the failures
Most pipelines are only tested when all goes well. In dev or QA only, never in production:

- **Rerun:** run a period twice, then compare the two with the `reconcile` skill, leaving out load times and run IDs.
- **Crash:** stop the job after the write and before the watermark moves, then run it again.
- **Incremental against full:** build the same period both ways. They must match.
- **Bad input:** feed each fault from the plan, and check the counts of loaded, set aside and filtered.

## 4. Record and check
Fill in `result`, `evidence` (a test name, run or query) and `version`. Only write `passed` for a test that ran and whose result you saw. Then:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/test_plan.py check knowledge/tests/<pipeline>.csv --for qa --version <commit>
```

Use `uat` and `prod` for later environments. Each includes the tests of the earlier ones. `/deploy` needs this to pass.

## 5. Keep them useful
- Unit and component tests run on every change, and block the merge.
- Every bug gets a test that fails before the fix.
- Fix a test that fails at random, or remove it and say so. Don't rerun it until it passes.
- Never change an expected result to match the output without establishing which is right.

## Report
Say what ran, on which version, what failed, what wasn't run and why. Don't call a pipeline tested when only the ordinary case was.

## Knowledge
Look up past incidents and exceptions in `knowledge/INDEX.md` for cases to test. Save rules that testing brought to light with the `knowledge-base` skill.
