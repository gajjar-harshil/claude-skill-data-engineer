---
name: data-product
description: Prepares everything people need to find, trust and use a published table or mart, including a guide, metrics, example queries, known issues, service promises and release notes. Use when a table is released to other teams, when consumers keep asking how to use it, or when its behaviour changes.
---

# Data product

Load the `data-engineer` skill first if it isn't loaded. Table: $ARGUMENTS

This describes the table as it is. Problems found go into a list for the user, not into the table.

1. Read its code, profile, contract, tests and knowledge entries. Look at how people really query it, if history is available.
2. Copy [template.md](template.md) to `docs/products/<table>.md` and fill it in. Link to facts kept elsewhere instead of copying them.
3. **Run every example query** with the `query-data` skill before including it.
4. For each measure, say what it may be added up over. Wrong totals are the most common mistake by consumers.
5. Be open about limits: what it doesn't contain, and when not to use it.
6. Fill the contract with the `data-contract` skill, when others depend on the table.
7. Build the page or site with the `share-report` skill.

**When it changes:** start from the product's entries in `knowledge/changelog.md` and write a release note in consumers' words: what changed, from when, the effect on their numbers with a before and after, and what they must do. Draft it for the user to send.

Ready when someone new could answer a real question with it, without asking the team.

## Knowledge
Check `knowledge/INDEX.md` first. Save questions and corrections from consumers.
