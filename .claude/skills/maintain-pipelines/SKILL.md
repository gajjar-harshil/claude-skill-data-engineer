---
name: maintain-pipelines
description: Plans and carries out the upkeep of running data pipelines, covering routine checks, table maintenance, cost, upgrades, access reviews, recovery tests, incidents and retiring old pipelines. Use when asked to maintain, upgrade, clean up or retire pipelines or tables, to set a maintenance routine, or to follow up an incident.
---

# Maintain pipelines

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

## Routine
Agree which apply, who owns each, and how it is scheduled. Automate the check and let a person decide on the fix.

| How often | Do |
| --- | --- |
| Daily | Failures, late data, quality errors, records set aside (`pipeline-ops` agent) |
| Weekly | Failed or skipped reconciliations, warnings that persist, slower or costlier jobs, old set-aside records, flaky tests |
| Monthly | Platform review (`review-platform` skill), growth compared with the estimate, table maintenance results, missed promises |
| Quarterly | Compliance `status` and changes in the law (`compliance` skill), access review, secret rotation, unused tables and pipelines, library and platform versions, alert tidy-up and retest (`set-up-alerts` skill), outdated knowledge (`kb.py check`) |
| Twice a year | Restore and rebuild test, runbook walk-through, review of requirements with the owners |

For a review, report findings ranked by risk and saving, with evidence. Change things one at a time and only as approved.

## Table maintenance
Follow the storage guide of the `data-engineer` skill for compaction, snapshots and statistics. Before a first clean-up, show what will be removed and how it limits recovery, and wait for approval.

## Upgrades
1. Read the release notes for every version in between, and list the changes that touch this project.
2. Upgrade one thing at a time, in dev first.
3. Compare results, run time and cost before and after on the same data.
4. Move it up through the environments with `/deploy`, and keep a way back.

Don't wait for the end of support, and don't take a major version on its first day without a reason.

## Incidents
1. **Assess:** what is wrong, since when, and who uses it. Tell the affected roles early.
2. **Contain:** propose pausing publication or restoring the last good version. The user decides.
3. **Fix** with the `debug-pipeline` skill, then repair past periods with `/backfill`.
4. **Confirm** with consumers that the numbers are right again.
5. **Learn:** complete [incident.template.md](incident.template.md) as `knowledge/incidents/<date>-<topic>.md`, starting it at step 1. Search earlier incidents for the same cause. Draft messages for the user to send. Write what happened, the cause, why no alert came sooner, and actions with an owner and date. Describe systems, not blame.

## Recovery test
An untested backup is a hope. In a separate environment, restore a table and rebuild one layer from raw. Measure the time and data loss against the agreed limits.

## Retiring
1. Show that it is unused: query history over a full business cycle, including year-end, and lineage.
2. Announce a date to consumer roles.
3. Pause the schedule and remove read access, but keep the data for an agreed time.
4. After that, with approval, remove the tables, jobs, secrets, permissions, alerts and docs. Keep what retention rules require.

## Knowledge
Check `knowledge/INDEX.md` for known issues first. Save incidents, causes that could return, version limits and retirement dates with the `knowledge-base` skill, and mark outdated entries as replaced. Record upgrades, retirements and manual fixes in the changelog.
