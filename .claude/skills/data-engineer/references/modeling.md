# Modeling

## Choosing a style
| Style | Use when | Cost |
| --- | --- | --- |
| Star schema | Reporting and analysis; the default for marts | Needs agreed dimensions |
| One wide table | One use, such as a dashboard extract or ML | Repeats logic if used for everything |
| Normalised | An integration layer with few sources | More joins |
| Data Vault | Many changing sources, strict audit needs and a team to run it | Many more tables and joins; needs automation and marts on top |

Most projects need only raw, cleaned and mart layers, with a star schema in the marts. Keep a layer only if it has a job.

If Data Vault is justified: hubs hold business keys, links hold relationships, satellites hold attributes with history. Agree the business keys first, since they are hard to change. Generate the code with the project's dbt package, add point-in-time and bridge tables only where queries are slow, and put personal data in separate satellites. Check that hubs and links hold no personal data either, because a business key such as an email address would survive an erasure.

Raw layers are append-only for pipelines, but deletion requests and retention must still reach them.

ETL or ELT: load first and transform in the warehouse by default. Transform before loading when sensitive data must not land there, or the target lacks the power.

## Details

- **Fact types:** transaction (one row per event), periodic snapshot (one per entity per period), accumulating snapshot (one per process, updated as it moves on). Don't mix them in one table.
- **Measures:** mark each as additive, semi-additive (balances don't add over time) or non-additive (store the numerator and denominator, not the ratio).
- **Different grains:** aggregate to a common grain before joining facts. Joining header amounts to lines multiplies them.
- **Dimension history:** type 1 when only the current value matters, type 2 when past facts must keep their old value. For type 2 use half-open ranges (`valid_from <= t < valid_to`) and test for overlaps and gaps.
- **Missing dimension rows:** point to an explicit "unknown" row instead of dropping the fact.
- **Units and currency:** store the original value, the converted value and the rate used.
- **Percentages that must total 100:** round with the largest-remainder method.

## Joining an old system to a new one
- Derive the cut-over point from data or one setting, never from dates scattered through the code.
- Check that both sides use the same date meaning (ordered, requested, shipped, invoiced), quantity rule and unit. Record any difference.
- Test for overlap and gaps at the boundary, and compare totals for the periods on each side.
- Map old identifiers to new ones in a table, and report the unmapped share by volume.

## Renaming or changing a table
Keep a view under the old name until every consumer has moved. See [compatibility.md](compatibility.md) for what is breaking.
