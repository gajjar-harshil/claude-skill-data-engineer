# Test data

Write the expected result before running the code. Otherwise the test only confirms what the code already does.

1. State what the function or table must do in each case, in words.
2. Create a few synthetic rows per case, in the source's real format. Never copy production rows.
3. Write the expected output by hand.
4. Keep the files beside the tests, small enough to check by eye.

| Group | Cases |
| --- | --- |
| Ordinary | One typical row, several rows, empty input |
| Values | Null, blank, zero, negative, very large, leading zeros, accents and other scripts |
| Dates | Month and year end, leap day, clock change, time zone boundary, future, placeholder such as 9999-12-31 |
| Keys | Exact duplicate, newer version of a row, child before its parent, missing parent, several parents |
| Delivery | The same file twice, late rows, a deleted row, an empty file, a cut-off file |
| Format | Wrong number of columns, wrong encoding, a delimiter inside a value |
| Drift | Added, removed, renamed and retyped column |

For each fault, state what should happen: loaded, set aside with a reason, or stopped. Then break the code on purpose once, to see the test fail.
