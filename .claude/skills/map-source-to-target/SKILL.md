---
name: map-source-to-target
description: Compares the source and destination of data and works out every transformation needed between them, as a column-by-column mapping. Use when planning how data moves from one system, file or layer to another, when asked what transformations are needed, or before building any new table from a source.
---

# Map source to target

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

Work backwards from the destination: it decides what is needed, and the source decides what is possible. The gap between them is the transformation work.

## 1. Destination
- **Purpose:** which decision, report, model, application or export uses it? Who uses it, and how fresh must it be?
- **Shape:** grain, key, columns, types, allowed values, history needed
- **Governance:** which sensitive columns are allowed here, and in what form (`data-governance` skill)
- **Limits of the platform:** type sizes, loading method, update support, partitioning, cost
- **Contract:** does the target already exist, and who else depends on it?

Take these from `knowledge/requirements/` when a record exists. If the user only names a source, ask what the data is for. If they only name a goal, propose the destination.

## 2. Source
Use the `understand-data` skill, or a current profile. Also establish which system is the authority for each field when several hold it, how to extract changes, and whether history exists. History that the source overwrites can't be recovered later, so raise that early.

## 3. Gap
| Compare | Typical transformation |
| --- | --- |
| Grain | Aggregate, split, explode nested lists, or deduplicate |
| Keys | Build a surrogate key, map identifiers between systems |
| Types and formats | Cast, parse dates, set the time zone, keep leading zeros |
| Codes and names | Look up, standardise, map to an agreed list |
| Units and currency | Convert, keeping the original and the rate |
| Empty values | Keep null, set an explicit default, or reject |
| Several sources | Priority order per field, match rules, and conflicts recorded |
| History | Snapshots or type 2 rows |
| Sensitive fields | Drop, mask or tokenise |
| Unstructured input | Extract fields, with a confidence and a link to the original |
| Not in the source | Derive it, find another source, or tell the user it can't be delivered |

## 4. Write the mapping
One row per target column, in `knowledge/mappings/<target>.csv`, with this header:

```
target_column,target_type,source_table,source_column,source_type,rule_type,transformation,empty_handling,status
```

- `rule_type`: `direct`, `convert`, `derive`, `lookup`, `aggregate`, `constant` or `generated`
- `transformation`: the exact rule in words or SQL. Required for everything except `direct`.
- `source_column`: separate several with `;`
- `status`: `confirmed` or `assumed`

Then check it against the real column lists:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/check_mapping.py" knowledge/mappings/fct_orders.csv \
  --source "raw.orders=id,status,amount" --target "order_id,status,amount"
```

If that path isn't filled in, look under `.claude/skills/map-source-to-target/` in the project, your home folder or the plugin's folder.

Also write down the table-level rules that don't fit a column: joins and their order, row filters, deduplication, and load pattern.

## 5. Agree
Show the user the source and destination, the transformations grouped by type, what can't be delivered, source columns left out, and assumed rules to confirm. Work one real record through by hand from source to target, with personal data masked.

Then build it with the `build-pipeline` skill, the `build-data-mart` skill or the `prepare-ml-data` skill. The mapping becomes the specification, and each rule in it needs a test.

## Knowledge
Check `knowledge/INDEX.md` for meanings and exceptions first. Save field authority, matching rules and default values that the user confirms with the `knowledge-base` skill.
