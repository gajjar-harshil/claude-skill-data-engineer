# Changelog

Changes to this toolkit, newest first. Add a line under "Unreleased" with every change. When it is installed anywhere, give those lines a version: major if something installed projects rely on stops working, minor for additions, patch for fixes.

## Unreleased
**For everyone who works with data**
- `analyze-data`, `build-dashboard`, `run-experiment` and `build-model`, with scripts for experiment sizes and results and for judging a model against a baseline
- Agent `analysis-reviewer`, an independent check of conclusions and models
- README start points by role; `magicrun` covers analysis, experiments and models

- README rewritten for GitHub, with every skill and agent listed, a banner image, and a `.gitignore`

## 1.0.0 - 2027-01-01
First complete version, built up in this order.

**Foundation**
- Shared standards and safety rules in the `data-engineer` skill, with guides for ingestion, streaming, unstructured data, modeling, performance, orchestration, reliability, storage and observability
- Skills `build-pipeline`, `debug-pipeline`, `query-data`, `review-data-code`, `data-quality`, `migrate-data`, `setup-project`, and the typed commands `deploy` and `backfill`
- Agents `data-modeler`, `pipeline-builder`, `pipeline-debugger`, `data-reviewer`, `data-quality-engineer`, `pipeline-ops`, `data-tracer`, `docs-keeper`, `data-readiness-analyst`
- Safety hooks, the installer and the tests

**Understanding and planning**
- `understand-data` with the `data-profiler` agent, for structured and unstructured data
- `knowledge-base`, `gather-requirements`, `map-source-to-target`, `change-data-logic`, and volume estimates

**Data for a purpose**
- `build-data-mart` and `prepare-ml-data`, with ML data treated as a kind of data mart

**Governance and operations**
- `data-governance`, `data-contract`, `compliance` with country and storage region rules
- `manage-environments` and `maintain-pipelines`
- `impact-analysis`, `data-product`, `review-platform`, `share-report`

**Proof and safety**
- `reconcile`, `set-up-alerts`, `test-pipeline`
- Backward compatibility guide and a column comparison that needs no contract

**Guided use**
- `magicrun`, for people who aren't data engineers
- A changelog for each project, kept by the `knowledge-base` skill
- The installer no longer replaces an earlier backup
