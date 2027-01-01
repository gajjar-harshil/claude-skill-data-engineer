---
name: build-pipeline
description: Builds or extends a data pipeline, warehouse table, dbt model, streaming job, document-processing pipeline or DAG end to end, from requirements through design, code, tests and review. Use when the user asks to ingest a source, create a fact or dimension table, or add a scheduled data job.
---

# Build a pipeline

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

1. **Requirements.** Follow the `gather-requirements` skill, or read the existing record in `knowledge/requirements/`. Its `design` check must pass before step 4 and its `build` check before step 5, unless the user accepts a recorded gap.
2. **Understand the source.** Follow the `understand-data` skill unless a current profile exists. Don't start the design until the grain, key, deletes and last complete period are known, or listed as assumptions the user has accepted.
3. **Map.** For a new table, follow the `map-source-to-target` skill to agree the transformations. For a data mart, the `build-data-mart` skill leads, or the `prepare-ml-data` skill when it serves a model, and this one does the building.
4. **Design.** Run the volume estimate from the `data-engineer` skill and create the register with the `data-governance` skill. For a new table or several related ones, use the `data-modeler` agent and give it the profile, estimate and register. Show the user the grain, key and load pattern. Wait for agreement only if there is a real choice to make or an existing table changes.
5. **Build.** Agree a contract with the `data-contract` skill if the data crosses a team or system boundary. Use the `pipeline-builder` agent for a self-contained pipeline, giving it the requirements, the full design, the mapping, the profile findings and a similar existing pipeline to copy. Make small changes yourself.
6. **Test.** Follow the `test-pipeline` skill for the code and the `data-quality` skill for the data. For a new pipeline, use the `data-quality-engineer` agent and give it the test plan. Record the results; the check for `qa` must pass.
7. **Review.** Use the `data-reviewer` agent on the changed files. Give it the requirements, not your opinion. Fix the real findings and rerun the tests.
8. **Document.** Add the changelog entry. Describe the table and its columns where the project keeps such docs. For a scheduled production pipeline add a runbook, a regular check with the `reconcile` skill and alerts with the `set-up-alerts` skill.
9. **Report.** Stop before deploying; the user runs `/deploy` for each environment in turn. Say how the `maintain-pipelines` routine should cover the new pipeline.

## Knowledge
Check `knowledge/INDEX.md` at step 1 and pass the relevant entries to each agent. Save design choices and newly stated rules with the `knowledge-base` skill.
