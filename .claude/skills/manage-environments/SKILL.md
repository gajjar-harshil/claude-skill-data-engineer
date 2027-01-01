---
name: manage-environments
description: Sets up and checks separate environments such as dev, QA, UAT and production, covering databases, access, data, settings and the order in which releases move between them. Use when creating or reviewing environments, when environments have drifted apart, or when asked how code and data should move from dev to production.
---

# Manage environments

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

## 1. Choose the environments
| Environment | Purpose | Data | Who deploys |
| --- | --- | --- | --- |
| dev | Build and try things, ideally one schema per developer | Synthetic or masked | Developers |
| qa | Automated and integration tests | Synthetic or masked, including awkward cases | CI |
| uat | Business users confirm results | Realistic and recent, masked unless approved | CI, after QA |
| prod | Real use | Real | CI, after approval |

Use only those that someone will really test in. A small team may need just dev and prod, plus a temporary schema for each change. An unused environment costs money and drifts.

## 2. Separate them
- **Region:** the agreed region from `knowledge/compliance/facts.json` in every environment that holds real data, including its backups and logs.
- **Storage:** own database or project for each. Production in its own account where the platform allows.
- **Identity:** a different service identity and secrets for each. Dev and QA identities can't write to production, enforced by permissions rather than by habit.
- **Compute and schedules:** separate, with cost limits. Keep schedules outside production paused unless needed.
- **Sources:** each reads its matching source system. If a lower environment must read a production source, it is read-only, approved and masked.
- **Outside effects:** lower environments must not email customers, call live APIs or write to live topics.
- **Code:** identical everywhere. Only settings differ, and they come from configuration. An `if env == "prod"` in the logic means that production was never tested.

## 3. Record them
Keep the order and facts in `.claude/environments.json`, lowest first. Names of secrets and identities are fine; their values are not.

```json
[
  {"name": "dev", "database": "ANALYTICS_DEV", "source": "SHOP_TEST", "identity": "svc_dev", "data": "masked", "approval": false, "production": false},
  {"name": "prod", "database": "ANALYTICS_PROD", "source": "SHOP_LIVE", "identity": "svc_prod", "data": "real", "approval": true, "production": true}
]
```

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/environments.py" check
```

If that path isn't filled in, look under `.claude/skills/manage-environments/` in the project, your home folder or the plugin's folder. Run it from the project root. It finds shared databases and identities, real data in lower environments, and gaps in the safety hook's list. It reads only this file, so confirm the real permissions separately.

## 4. Move changes up
One built version moves dev, QA, UAT, production, in that order, without being rebuilt. The `/deploy` command uses the release log in `knowledge/releases.csv` to check this.

| To enter | Needs |
| --- | --- |
| qa | Review done, CI passes, and the tests marked `qa` pass |
| uat | The tests marked `uat` or earlier in the plan from the `test-pipeline` skill pass |
| prod | The whole plan passes, including business sign-off, peak volume, alerts and rollback; runbook ready |

**Urgent fixes** still go through at least one lower environment, with the smallest change that works. If the user approves skipping a step, record why, and run the skipped checks straight afterwards.

Keep unfinished work out with small changes or a setting that is off by default, not with long-lived branches per environment.

## 5. Find drift
Compare environments for schema, code version, settings, permissions and schedules. Anything changed by hand goes back into code or is undone. Refresh lower data on a schedule, masking it **before** it arrives.

Create environments and permissions through the project's infrastructure code, and show the plan for approval before applying it.

## Knowledge
Save approved exceptions, such as a lower environment reading a live source, with the `knowledge-base` skill, including an end date.
