# Explaining a difference

Use this when two figures that should agree don't. Change neither side.

1. **Name both sides:** source, query, filters, time of extraction, and the exact figure.
2. **Make them comparable:** same grain, period, filters, currency, unit, time zone and treatment of cancelled or deleted rows. Many differences end here.
3. **Narrow it down.** Split the totals by day, then source, status or category, until the difference sits in a few slices. Differences can cancel out, so look at absolute differences per slice, not only the total.
4. **Compare keys in those slices:** only on side A, only on side B, on both with different values.
5. **Name each cause:** timing, filter, fan-out or dropped rows in a join, duplicates, conversion, rounding, time zone, late or deleted rows.
6. **Keep a running balance** until nothing is left, or only the agreed tolerance:

   | Step | Rows | Amount | Left to explain |
   | --- | --- | --- | --- |
   | Difference at the start |  |  |  |
   | Cause 1, with proof |  |  |  |

7. **Say which side is right,** and for what purpose. Both can be right under different definitions; record that.

Never write "rounding" without showing the rows that prove it. Report what is unexplained as unexplained.
