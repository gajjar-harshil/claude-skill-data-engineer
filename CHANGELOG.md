# Changelog

All notable changes to this toolkit, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/). Add a line under "Unreleased" with every change.

## Unreleased

## 1.1.0 - 2027-01-01
### Added
- Skills `analyze-data`, `build-dashboard`, `run-experiment` and `build-model`, with scripts for experiment sizes and results and for judging a model against a baseline
- Agent `analysis-reviewer`, an independent check of conclusions and models
- Claude Code plugin and marketplace manifests in `.claude-plugin/`, sharing the same skills, agents and hooks as `install.py`
- Automated checks on GitHub, issue and pull request templates, a contributing guide, a security policy and a code of conduct

### Changed
- `magicrun` covers analysis, experiments and models
- README rewritten for GitHub, with start points by role, every skill and agent, and a banner image
- Code formatted and checked with Ruff; tests split into one file per area

### Fixed
- `deploy` finds the environment script in every kind of install, and other script paths mention the plugin's folder

## 1.0.0 - 2027-01-01
### Added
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
