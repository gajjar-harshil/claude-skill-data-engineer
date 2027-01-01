---
name: impact-analysis
description: Shows what a table, column or function is built from, everything that depends on it, who uses it, and the safe order for changing it. Use before changing, renaming or removing anything shared, or when asked "what breaks if", "who uses this" or for lineage.
---

# Impact analysis

Load the `data-engineer` skill first if it isn't loaded. Subject: $ARGUMENTS

This answers the question. It doesn't make the change.

1. **Trace the code:**
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/lineage.py" fct_orders --column status
   ```
   If that path isn't filled in, look under `.claude/skills/impact-analysis/` in the project, your home folder or the plugin's folder. If dbt's manifest is current, or the warehouse or catalogue records lineage, compare with it: those see more.
2. **Look outside the code:** query history for the last 90 days, or a full business cycle for tables used at month or year end; dashboards, exports, shares, ML features, spreadsheets, and consumers named in contracts.
3. **Read each place that matters.** A mention isn't proof of a dependency, and a name built at run time won't be found.
4. **Judge the effect** on each: breaks with an error, silently gives different numbers, or unaffected. The silent ones are the most dangerous.
5. **Checks:** which tests cover the subject, which will fail as intended, and which consumers have none.
6. **Report:**
   - Verdict: safe, safe with steps, or don't change yet
   - Table of affected items, with the effect, evidence and owner role
   - The safe order: as in [the compatibility guide](../data-engineer/references/compatibility.md), moving consumers from the nearest outward
   - What couldn't be seen

Never list a dependency without a file and line, a query record or a named source. For a large result, use the `share-report` skill. To carry out the change, use the `change-data-logic` skill.

## Knowledge
Check `knowledge/INDEX.md` for known consumers and deliberate rules. Save consumers outside the repository that you learn of.
