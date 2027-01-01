---
name: migrate-data
description: Plans and carries out a move between warehouses, orchestrators, SQL dialects or table formats, or the replacement of a legacy pipeline, with proof that results match. Use for platform migrations, stored procedure to dbt conversions and system cut-overs.
---

# Migrate data or pipelines

Load the `data-engineer` skill first if it isn't loaded. Migration: $ARGUMENTS

First use the `gather-requirements` skill for deadlines, owners, limits and compliance.

1. **Inventory** data volumes, sensitive data, tables, jobs, consumers, schedules, permissions, size and last use. Propose dropping what nobody uses. Profile the rest with the `understand-data` skill.
2. **Order** the work in slices by dependency, each delivering something that can be checked. Start with one small but complete slice.
3. **Choose formats and layout** with the storage guide of the `data-engineer` skill.
4. **Agree what "matching" means** before converting: counts, totals, key-level comparison, tolerances, and known defects to keep or fix.
5. **Convert** logic without improving it at the same time. Record oddities and change them later, separately.
6. **Check where platforms differ:** null ordering, integer division, division by zero, decimal and timestamp precision, rounding, upper and lower case in text comparisons, trailing spaces, joining text with nulls, date format codes, time zones, week numbering, identifier case, empty string versus null, regular expressions, merges with duplicate keys, and merges that delete rows missing from the source. List each rewrite where the meaning could change.
7. **Load history** in batches, recording what has been validated.
8. **Run both in parallel** through at least one full business cycle, such as a month end. Use the `reconcile` skill on every table and explain each difference. Report a table that couldn't be compared as not checked, never as passed.
9. **Keep old names working** through views or aliases until each consumer has moved.
10. **Cut over** with a written plan: freeze, final sync, checks, go or no-go owner, and a rollback with its deadline. The user starts it.
11. **Retire** the old system only after an agreed quiet period and the user's approval.

Keep the slice status in a file in the repository so work can resume in a later session.

## Knowledge
Pass the relevant entries from `knowledge/INDEX.md` into each slice. Save every accepted difference with the `knowledge-base` skill.
