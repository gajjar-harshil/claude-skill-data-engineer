# Orchestration and delivery

- Tasks should be small enough to rerun alone and should pass references, not data.
- Schedule on fixed clock times with an explicit time zone. Check behaviour when daylight saving changes.
- Prevent overlapping runs of the same pipeline, unless each run owns a separate partition.
- Use data-arrival triggers or sensors with a timeout instead of guessed delays between pipelines.
- Retry transient errors with backoff. Don't retry failed quality checks or bad SQL.
- Stop calling a source that keeps failing, and resume after a pause, instead of letting every task retry against it.
- Trigger on arrival when input times vary; use a schedule when consumers need a fixed time. With a trigger, still alert if nothing arrives.
- Set a timeout on every task: a hung job raises no failure alert.
- Keep top-level DAG code free of queries and API calls, since the scheduler runs it repeatedly.
- Decide explicitly whether missed runs catch up.

## Alerts
Use the `set-up-alerts` skill.

## CI/CD
Everything that defines the system lives in git: transformations, DAGs, contracts, tests, infrastructure and access rules. Protect the main branch and require a review.

On each change, cheapest first:
1. Lint, compile and scan for secrets
2. Unit tests on small synthetic data
3. Contract check for breaking changes
4. Build only the changed models and what depends on them, in a schema for this change that is removed afterwards
5. Data tests on that build
6. Comparison with production: rows added, removed and changed, attached to the review

- Keep it affordable with unchanged parents read from production, or with samples. Samples can break joins, so sample by key.
- A zero-copy clone of production also copies its personal data. Carry over the masking and access rules, and check them, before developers can read it.
- CI uses its own short-lived credentials, with no write access to production.
- Deploy the same version to every environment, with settings kept outside the code. Show the infrastructure plan for approval before applying it.

## Rollback
Know it before deploying: the previous artifact, table time travel or a kept copy. Reverting code does not revert data already written.
