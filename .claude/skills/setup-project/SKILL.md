---
name: setup-project
description: Prepares a data project for Claude by finding its platform, environments, layers and commands, then writing CLAUDE.md and the protected-database list. Use the first time in a project, or when those files are missing or out of date.
---

# Set up a project

1. Read the README, dependency files, dbt and orchestration config, CI files and two or three representative pipelines. Don't open credential files or `.env`.
2. Work out the tools and versions, environments and their databases, layers and naming, schedules, test, lint and run commands, the deploy method, and one good example of each kind of pipeline.
3. Find hints about countries as the `compliance` skill describes. Ask the user, in one message, only what the repository can't answer. Include company-wide standards that would otherwise be asked for every pipeline: approved tools, Git and release process, data classes, retention, security and regional rules, budget and cost tags, alert channel. Always confirm the countries of the organisation, the people in the data and the storage, and save them in `knowledge/compliance/facts.json`. Always confirm which databases must never be written to and which are production.
4. Draft from [CLAUDE.template.md](CLAUDE.template.md), leaving out empty sections. If `CLAUDE.md` exists, add what is missing and keep the user's text.
5. Write `.claude/data-guard.json`, which the safety hook reads:
   ```json
   {"read_only": ["SOURCE_DB"], "production": ["prod", "ANALYTICS_PROD"]}
   ```
   `read_only` takes the first part of a table's full name. `production` takes database and target names.
6. With more than one environment, write `.claude/environments.json` and check it with the `manage-environments` skill.
7. Check that each command you wrote down works, using only harmless ones such as lint, parse or a version check. Mark the rest as unverified.

8. Suggest the most important unprofiled sources to run through `/understand-data` next.

Keep `CLAUDE.md` under about 150 lines. Link to existing documents instead of copying them, and include no secrets or personal details.

## Knowledge
Save facts the user gives about the data with the `knowledge-base` skill. Mention that changes will be recorded in `knowledge/changelog.md`. Short, always-needed rules can also go in `CLAUDE.md`, linking to the entry.
