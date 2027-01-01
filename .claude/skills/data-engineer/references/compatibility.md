# Backward compatibility

What people and systems use today keeps working until they have moved. This covers tables, views, files, messages, exports, APIs, metrics, ML features and job settings.

## Four questions for every change
1. **Old consumers, new output:** do existing queries, reports and exports still run, and give the same numbers?
2. **New code, old data:** can it read rows, files and messages in the old format, including history, set-aside records and anything still in a queue?
3. **Old code, new data:** after a rollback, can the previous version read what the new one wrote? If not, there is no real way back.
4. **Both at once:** during a release, old and new jobs may run side by side. Do they damage each other's output?

## What is safe
| Change | Effect | Do |
| --- | --- | --- |
| Add a column that may be empty | Safe for named columns. Breaks `SELECT *` into a fixed table, unions, and files read by position. | Add at the end |
| Widen a type, such as int to bigint | Usually safe in a warehouse; can break typed code, files and BI extracts | Test the consumers |
| Remove, rename, narrow or retype a column | Breaks with an error | Add the new one beside the old |
| Change meaning, unit, grain, key, time zone or rounding | **No error, different numbers** | New name or new version, never in place |
| New code value, or empty where it never was | Filters and joins quietly drop rows | Announce it; check consumers' filters |
| Add a required field to messages | Old producers fail | Make it optional with a default |
| Change a default setting or parameter | Existing jobs behave differently | Keep the old default |
| Change a stream's keys, state or checkpoint format | It can't resume | New checkpoint, with a planned replay |

## Change without breaking: expand, move, contract
1. **Expand:** add the new column, table or version beside the old. Fill both from one piece of logic, and check that they agree.
2. **Move:** tell consumer roles what changes, what to do and by when. Move them one at a time.
3. **Contract:** remove the old one only when query history shows no use over a full business cycle, the date has passed, and the user approves.

Expand and contract are separate releases. Never ship both together, as that removes the way back.

- A view with the old name and columns is the cheapest bridge. Check its permissions and speed.
- Put a major version in the name when two must live together, such as `fct_sales_v2`. Give the old one an end date, or both stay for ever.
- History isn't recalculated by a code change. Say whether old periods follow the old rule or the new one, and mark the date in the table's description.

## When breaking is right
Wrong numbers, a legal duty or a security problem can justify it. Say who is affected and what they must do, get the user's approval, and announce it before release, not after.
