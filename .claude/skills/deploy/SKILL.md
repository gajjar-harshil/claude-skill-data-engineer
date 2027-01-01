---
name: deploy
description: Checks, deploys and verifies a data pipeline change in one named environment.
argument-hint: <environment> [what to deploy]
disable-model-invocation: true
---

# Deploy

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

If no environment was named, ask. Deploy to that one only.

Fix the exact version first, such as a commit. Then check that it has passed the earlier environments:

```bash
python3 "${CLAUDE_SKILL_DIR}/../manage-environments/scripts/environments.py" can-deploy --env <environment> --version <commit>
```

If that path isn't filled in, look for the `manage-environments` skill's folder beside this one. If the project has no `.claude/environments.json`, offer to create it with the `manage-environments` skill. If the check fails, stop. Only the user can approve an exception, and it is recorded with the reason.

**Before**
1. Find the project's documented deploy method and follow it. If there is none, propose one and wait.
2. Show what will change: the unreleased entries of the changelog (`changelog.py list --unreleased`, in the `knowledge-base` skill), commits or diff, tables affected, and schedules that will start or pause.
3. Confirm that every change in this release has a changelog entry, lint and quality checks pass, the change was reviewed, and the environment check above succeeds. Except for dev, run the plan check of the `test-pipeline` skill for this environment and version; it must pass. Report anything skipped.
4. Confirm that the target region, and that of its backups and logs, is the agreed one. Check for breaking schema or contract changes, affected consumers from lineage, a needed backfill, missing settings or permissions, and a scheduled run about to start.
5. For a first production release, run the `production` check of the `gather-requirements` skill. Confirm that the alert check of the `set-up-alerts` skill passes and its alerts were tested, the runbook exists, and someone owns it.
6. Confirm that the `data-governance` skill's gate passes.
7. Confirm that existing consumers keep working, following [the compatibility guide](../data-engineer/references/compatibility.md). A release that adds something new must not also remove the old.
8. State how to roll back both the code and the data, and confirm that the previous version can read data written by the new one. For production, show the exact command and wait for approval.

**Deploy** using that command. Never add a force or skip-checks option. If it fails partway, stop and report the state.

**After**
1. Confirm the new version is live and schedules are in the intended state.
2. Run or wait for one cycle, then check its status, row counts, freshness, quality results and reconciliation with the source.
3. Record the result with the same script: `record --env <environment> --version <commit> --result passed --by <role>`. Use `failed` or `rolled back` when that is what happened. Record `passed` only when the checks above succeeded, and for UAT only after the business role signed off.
4. For production, mark the entries that went live with `changelog.py release --version <commit>`. Name them with `--title` if others are still waiting. Record a rollback as a new entry.
5. Report what was deployed, where, the results and anything to watch.

## Knowledge
Check `knowledge/INDEX.md` for known issues in this environment. Save any new one with the `knowledge-base` skill.
