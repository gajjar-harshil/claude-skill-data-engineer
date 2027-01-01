---
name: data-contract
description: Writes, checks and versions data contracts that fix the schema, meaning, freshness, quality and ownership promised between the producer and consumers of a dataset, and finds breaking changes. Use when teams or systems depend on each other's data, when a source schema keeps changing, or before changing a shared table.
---

# Data contracts

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

A contract is worth its upkeep where data crosses a team, company or system boundary, or feeds something critical. Tables used inside one pipeline need tests, not contracts.

## Write one
1. Find out who produces and who consumes the data, and what the consumers really use.
2. If the project already has a format, such as dbt model contracts, a schema registry or the Open Data Contract Standard, use that. Otherwise copy [contract.template.yml](contract.template.yml) to `contracts/<dataset>.yml`. This short form can be exported to the open standard at any time.
3. Fill it from the profile, requirements, mapping and governance register. Promise only what history shows can be met.
4. Have the producer's and consumers' roles agree. A contract that only the consumer wrote is an **expectation**: mark it `status: draft` and still check incoming data against it.

## Enforce it
- **On arrival:** check each batch or message before loading. Handle violations as the reliability guide of the `data-engineer` skill describes.
- **In the producer's CI:** compare the new version with the live one.
- **On publishing:** test the output against its own contract.
- **Running:** monitor freshness and quality promises.

```bash
C="${CLAUDE_SKILL_DIR}/scripts/check_contract.py"
python3 "$C" contracts/orders.yml --columns "order_id:bigint,status:varchar"   # against real columns
python3 "$C" contracts/orders.yml --previous old_orders.yml                      # against the last version
python3 "$C" contracts/orders.yml --export-odcs orders.odcs.yaml                  # Open Data Contract Standard
```

If that path isn't filled in, look under `.claude/skills/data-contract/` in the project, your home folder or the plugin's folder. Get the last version from git. For a table without a contract, compare the columns in use now with the new ones: `compare_schema.py --old "id:int" --new "id:bigint,note:text"`, in the same folder. Use the export for catalogues and other companies, and keep the short file as the one you edit.

## Change it
| Change | Breaking? | Version |
| --- | --- | --- |
| Description, owner | No | Patch |
| New optional column, stricter promise | No | Minor |
| Column removed, renamed or retyped; key, grain, unit or meaning changed; a column may now be empty; new code values; weaker promise | Yes | Major |

For a breaking change, list the consumers from lineage and follow [the compatibility guide](../data-engineer/references/compatibility.md). The script can't detect a change of meaning, so ask about it.

When a source breaks its contract, keep the last good data published, tell the producer with evidence, and don't quietly adapt to the change.

## Knowledge
Check `knowledge/INDEX.md` first. Save agreed exceptions, notice periods and known producer habits with the `knowledge-base` skill.
