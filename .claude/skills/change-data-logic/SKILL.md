---
name: change-data-logic
description: Safely changes a business rule, metric definition, filter or join in an existing table, with a before and after comparison and a check of everything downstream. Use when a change would alter numbers people already rely on, or a table or column is renamed or removed.
---

# Change existing data logic

Load the `data-engineer` skill first if it isn't loaded. Change: $ARGUMENTS

1. **Restate the rule** before and after in plain words, with one example record that changes and one that doesn't. Confirm with the user if it can be read in more than one way.
2. **Find every copy and consumer** with the `impact-analysis` skill. Search for the table, the columns and the same logic written elsewhere. Include dashboards, exports and ML features, and name consumers you can't see from the repository.
3. **Choose how existing users keep working**, following [the compatibility guide](../data-engineer/references/compatibility.md). A changed meaning gets a new name or version unless the user approves changing it in place.
4. **Save a baseline** in dev, after profiling the columns involved with the `understand-data` skill: row count, key count and main totals by period.
5. **Change it in one place.** If the logic is duplicated, suggest consolidating it.
6. **Build beside the old version**, as a candidate table or in a dev schema, without replacing the live one.
7. **Compare** with the `reconcile` skill, by period and main category: rows added, removed and changed, and the difference in totals. Explain every difference by the new rule. An unexplained difference is a bug until shown otherwise.
8. **Update** the contract if there is one, following the `data-contract` skill, and tests, column descriptions and comments to match. For a rename, leave a view under the old name.
9. **Test** with the `test-pipeline` skill and **review** with the `data-reviewer` agent.
10. **Log** the change in the changelog, with its measured effect on numbers.
11. **Report** the comparison table, who is affected, whether history needs reprocessing, and how to undo it.

## Knowledge
Check `knowledge/INDEX.md` at step 1, since the current behaviour may be deliberate. Save the new rule with the `knowledge-base` skill, replacing the old entry.
