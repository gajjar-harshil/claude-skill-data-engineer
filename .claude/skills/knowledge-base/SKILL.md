---
name: knowledge-base
description: Saves and looks up what the user has said about their data, such as what a field or code means here, a use case that differs from the normal one, business rules, exceptions and decisions, and keeps the changelog of data and pipeline changes. Use whenever the user explains, corrects or decides something about their data, says "remember" or "in our case", or asks what is already known, what changed, or when.
---

# Knowledge base

Each project keeps its knowledge in `knowledge/`, one short file per fact, with a generated `INDEX.md`. Requirements, profiles, source-to-target mappings, governance registers and ML data cards sit in its `requirements/`, `profiles/`, `mappings/`, `governance/` and `datasets/` folders. It belongs to the project and its team, so it is committed with the code. Load the `data-engineer` skill too if data work follows.

**What the user has confirmed about their data beats general knowledge, documentation and how the data looks.** It applies only within its recorded scope.

## Look up
Read `knowledge/INDEX.md` before interpreting, designing, changing or judging data. Open the entries that touch the tables, columns or use case at hand. To search:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/kb.py" find "order date"
```

## Save
Save as soon as the user says it, not at the end of the task. Then tell them in one line what was saved and for which scope.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/kb.py" add --kind use-case \
  --title "Returns count as demand for spare parts" --subject "fct_sales.return_qty" \
  --applies-to "spare parts forecast" \
  --here "Add returned quantity to demand, because returned parts are replaced." \
  --normally "Returns are subtracted from sales." \
  --source "user"
```

If that path isn't filled in, look under `.claude/skills/knowledge-base/` in the project, your home folder or the plugin's folder. Run it from the project root.

| Kind | Save when |
| --- | --- |
| `use-case` | Data is used in a way that differs from its usual meaning |
| `meaning` | A table, column, code, unit or empty value is explained |
| `rule` | A calculation, filter, exclusion or threshold is stated |
| `decision` | A choice is made between real options; include the reason |
| `issue` | A known problem, past incident or limit should not be rediscovered |

- **Scope:** record the use case being discussed. Use `project` only if the user says it always applies. If the scope is unclear and matters, ask.
- **Status:** `confirmed` only if the user or an authoritative document said it. Anything you worked out yourself is `--status assumed`; ask about it when it matters.
- **Example:** add `--example` with a made-up record when the rule could be misread.
- **Don't save** one-off instructions, things the code already shows plainly, secrets, personal data, or people's names. Use a role for the source, such as "user" or "finance team".

## When facts conflict
- **Different scopes:** both can be true. Keep both, and use the one whose scope matches the task.
- **Same scope, and the user has changed their mind:** save the new entry with `--replaces <old-entry>`. The old one is kept and marked as replaced.
- **Unclear, or the data contradicts the entry:** show the user both and ask. Never quietly pick one.

After a change, find the code, tests and docs built on the old entry and tell the user what is affected.

## Changelog
`knowledge/changelog.md` is the standard log where anyone, technical or not, can see what changed in a pipeline. It covers data, pipelines, definitions and settings. Entries in the knowledge base say what is true now; the changelog says what changed, when, why, and who approved it.

**Add an entry when a change is finished**, in the same commit as the change:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/changelog.py" add --pipeline sales_daily --type changed --title "Returns leave net sales" \
  --objects "mart.fct_sales.net_amount" --what "Returns were included, now they are subtracted" \
  --why "Finance definition" --numbers "Net sales about 2% lower, from 2026-01 on" --approved-by "finance lead" --reference "PR 214"
```

- **Include** new, changed and removed tables and columns, logic, fixes, backfills and manual data corrections, schedules, access, and settings. Leave out formatting and work that never left a branch.
- **Write for the people who use the data.** Measure the effect on numbers; if you didn't, write "not measured". Use `--breaking` and `--users-must` when they have to act.
- **Never rewrite history.** Correct an entry, or record a rollback, with a new one.
- After a production release, `release --version <commit>` marks the entries that went live.
- Use the pipeline's exact scheduled name every time, or its history splits in two.
- `list --pipeline <name>` answers "what changed in this pipeline", `list --object <name>` the same for a table, and `check` finds gaps in the entries.
- A `CHANGELOG.md` the project already has stays as it is. If it covers data changes, ask which one to use rather than keeping both.

When starting on a project with no changelog, begin from now. Older changes can be drafted from Git history, marked as such, if the user wants them.

## Keep it true
After a release, and every quarter, run `kb.py check`. It lists old and unconfirmed entries, files they name that no longer exist, and an outdated index. Then compare the entries that matter with the code and the data. Propose each correction as "it says, but in fact", and apply it after the user agrees. Cut what repeats another entry.

## Use
- When an entry changes how you do something, say so: "Using your rule that returns count as demand for spare parts."
- Where code implements an unusual rule, name the entry in a comment, such as `-- knowledge: returns-count-as-demand-for-spare-parts`, and add a test for it.
- Before applying an entry outside its scope, ask.

People can edit the files directly. Afterwards run `kb.py index`, which also reports broken entries. Run it too after adding requirements, a profile, mapping or data card.
