#!/usr/bin/env python3
"""Compare two sides of the same data: source and target, two layers, or old and new.

Both tables reachable from one connection: print read-only SQL for one step at a
time, and run it with the query-data skill.

    reconcile.py sql totals --a raw.orders --b mart.fct_orders --sum amount --slice order_date
    reconcile.py sql keys   --a raw.orders --b mart.fct_orders --key order_id
    reconcile.py sql rows   --a raw.orders --b mart.fct_orders --key order_id
    reconcile.py sql values --a raw.orders --b mart.fct_orders --key order_id --compare amount,status --tolerance amount=0.01

Two different systems: run the same summary on each, save both as CSV, and compare.

    reconcile.py compare a.csv b.csv --key order_date --tolerance amount=0.1% --name orders --log knowledge/reconciliation.csv

A name that differs between the sides is written name_in_a:name_in_b.
compare exits 0 for PASS, 1 for FAIL and 2 for NOT CHECKED.
"""

import argparse
import csv
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

LOG = ["checked_at", "name", "rows_a", "rows_b", "only_a", "only_b", "different", "verdict"]


def pairs(text):
    result = []
    for item in filter(None, (part.strip() for part in text.split(","))):
        a, _, b = item.partition(":")
        for name in (a, b or a):
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                raise argparse.ArgumentTypeError(f"not a plain column name: {name}")
        result.append((a, b or a))
    return result


def table(text):
    if not re.fullmatch(r"`?[\w$-]+(\.[\w$-]+)*`?", text):
        raise argparse.ArgumentTypeError(f"not a table name: {text}")
    return text


def tolerances(items):
    """Return {column: (amount, is_percent)}."""
    result = {}
    for item in items:
        name, sign, value = item.partition("=")
        number = decimal(value.rstrip("%"))
        if not sign or number is None or number < 0:
            sys.exit(f"Use column=0.01 or column=0.5%: {item}")
        result[name.strip()] = (number, value.endswith("%"))
    return result


def decimal(text):
    try:
        number = Decimal(text.strip())
        return number if number.is_finite() else None
    except (InvalidOperation, AttributeError):
        return None


def build_sql(args):
    where = {
        side: " and ".join(f"({w})" for w in (args.where, extra) if w)
        for side, extra in (("a", args.where_a), ("b", args.where_b))
    }

    def source(side, columns, distinct=False):
        picked = ", ".join(columns)
        return f"select {'distinct ' if distinct else ''}{picked} from {getattr(args, side)}" + (
            f" where {where[side]}" if where[side] else ""
        )

    if args.step == "totals":
        parts = []
        for index, side in enumerate("ab"):
            columns = [f"{pair[index]} as {pair[0]}" for pair in args.slice]
            for other in "ab":
                columns.append(f"{'count(*)' if other == side else '0'} as rows_{other}")
                columns += [
                    f"{f'coalesce(sum({pair[index]}), 0)' if other == side else '0'} as {pair[0]}_{other}"
                    for pair in args.sum
                ]
            group = f" group by {', '.join(pair[index] for pair in args.slice)}" if args.slice else ""
            parts.append(source(side, columns) + group)
        slices = [pair[0] for pair in args.slice]
        measures = ["rows"] + [pair[0] for pair in args.sum]
        shown = slices + [
            f"sum({m}_a) as {m}_a, sum({m}_b) as {m}_b, sum({m}_a) - sum({m}_b) as {m}_diff" for m in measures
        ]
        tail = f"\ngroup by {', '.join(slices)}\norder by {', '.join(slices)}" if slices else ""
        return f"select {', '.join(shown)}\nfrom (\n  {parts[0]}\n  union all\n  {parts[1]}\n) both_sides{tail}"

    keys = [pair[0] for pair in args.key]

    def keyed(side, distinct=True):
        return source(side, [f"{pair['ab'.index(side)]} as {pair[0]}" for pair in args.key], distinct)

    def missing(side, other, columns):
        match = " and ".join(f"o.{key} = s.{key}" for key in keys)
        return (
            f"select {columns} from ({keyed(side)}) s\n"
            f"where not exists (select 1 from ({keyed(other)}) o where {match})"
        )

    if args.step == "keys":
        parts = [
            missing("a", "b", "'keys only in a' as finding, count(*) as total"),
            missing("b", "a", "'keys only in b' as finding, count(*) as total"),
        ]
        for side in "ab":
            parts.append(
                f"select 'repeated keys in {side}' as finding, count(*) as total from (select {', '.join(keys)} "
                f"from ({keyed(side, False)}) k group by {', '.join(keys)} having count(*) > 1) d"
            )
            parts.append(
                f"select 'rows with an empty key in {side}' as finding, count(*) as total from ({keyed(side, False)}) k "
                f"where {' or '.join(f'{key} is null' for key in keys)}"
            )
        return "\nunion all\n".join(parts)
    if args.step == "rows":
        return "\nunion all\n".join(
            missing(side, other, f"'only in {side}' as finding, " + ", ".join(f"s.{k}" for k in keys))
            for side, other in ("ab", "ba")
        )

    limits = tolerances(args.tolerance)
    unknown = set(limits) - {pair[0] for pair in args.compare}
    if unknown:
        sys.exit(f"Tolerance for a column that isn't compared: {', '.join(sorted(unknown))}")
    checks = []
    for name, _ in args.compare:
        a, b = f"a.{name}", f"b.{name}"
        differs = f"{a} <> {b}"
        if name in limits:
            limit, percent = limits[name]
            differs = f"abs({a} - {b}) > " + (f"abs({b}) * {limit} / 100.0" if percent else str(limit))
        checks.append(
            f"sum(case when {differs} or ({a} is null and {b} is not null) or ({a} is not null and {b} is null) "
            f"then 1 else 0 end) as {name}_differs"
        )
    sides = [
        source(side, [f"{pair[index]} as {pair[0]}" for pair in args.key + args.compare])
        for index, side in enumerate("ab")
    ]
    return (
        "select count(*) as rows_matched,\n  "
        + ",\n  ".join(checks)
        + f"\nfrom ({sides[0]}) a\njoin ({sides[1]}) b on "
        + " and ".join(f"a.{key} = b.{key}" for key in keys)
    )


def load(path, keys, index):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = [name.strip() for name in reader.fieldnames or []]
        reader.fieldnames = columns
        absent = [pair[index] for pair in keys if pair[index] not in columns]
        if absent:
            sys.exit(f"{path}: no column {', '.join(absent)}")
        rows = {}
        for row in reader:
            if None in row or None in row.values():
                sys.exit(f"{path}: line {reader.line_num} has the wrong number of values")
            key = tuple(row[pair[index]].strip() for pair in keys)
            if key in rows:
                sys.exit(f"{path}: key {' / '.join(key)} appears more than once. Use the full key, or summarise first.")
            rows[key] = row
    return columns, rows


def compare(args):
    limits = tolerances(args.tolerance)
    columns_a, a = load(args.a, args.key, 0)
    columns_b, b = load(args.b, args.key, 1)
    renamed = dict(args.rename)
    measures = [(c, renamed.get(c, c)) for c in columns_a if c not in [pair[0] for pair in args.key]]
    expected = {pair[1] for pair in args.key} | {name for _, name in measures}
    lacking = [f"{c} (only in a)" for c, other in measures if other not in columns_b]
    lacking += [f"{c} (only in b)" for c in columns_b if c not in expected]
    if lacking:
        sys.exit(
            f"Columns don't line up: {', '.join(lacking)}. Use --rename a:b, or select the same columns on both sides."
        )
    unknown = set(limits) - {name for name, _ in measures}
    if unknown:
        sys.exit(f"Tolerance for an unknown column: {', '.join(sorted(unknown))}")

    only_a, only_b = [k for k in a if k not in b], [k for k in b if k not in a]
    both, different = [k for k in a if k in b], set()
    lines = []
    for name, other in measures:
        gaps = []
        for key in both:
            left, right = a[key][name].strip(), b[key][other].strip()
            x, y = decimal(left), decimal(right)
            if x is not None and y is not None:
                limit, percent = limits.get(name, (Decimal(0), False))
                if abs(x - y) > (abs(y) * limit / 100 if percent else limit):
                    gaps.append((abs(x - y), key, f"{left} against {right}"))
            elif left != right:
                # Text values may be personal, so they are not printed.
                gaps.append(
                    (Decimal("Infinity"), key, "one side is empty" if not left or not right else "text differs")
                )
        different |= {gap[1] for gap in gaps}
        numbers = [[decimal(row[column]) for row in side.values()] for side, column in ((a, name), (b, other))]
        if all(n is not None for side in numbers for n in side):
            total_a, total_b = map(sum, numbers)
            note = ", but single rows differ and cancel out" if gaps and total_a == total_b else ""
            lines.append(f"{name}: total {total_a} against {total_b}, difference {total_a - total_b}{note}")
        if gaps:
            lines.append(f"{name}: {len(gaps)} of {len(both)} matching keys differ")
            lines += [f"  {' / '.join(key)}: {text}" for _, key, text in sorted(gaps, key=lambda g: -g[0])[: args.show]]

    print(f"Rows: {len(a)} in a, {len(b)} in b, {len(both)} keys on both sides")
    for side, keys in (("a", only_a), ("b", only_b)):
        if keys:
            print(f"Only in {side}: {len(keys)}, such as {', '.join(' / '.join(k) for k in keys[: args.show])}")
    print("\n".join(lines))
    if not a and not b:
        verdict, code = "NOT CHECKED", 2
        print("Both sides are empty, which proves nothing. Check the period and filters.")
    else:
        code = int(bool(only_a or only_b or different))
        verdict = ("PASS", "FAIL")[code]
        if not measures:
            print("Only keys were compared; there are no other columns.")
    if args.log:
        new = not args.log.exists()
        args.log.parent.mkdir(parents=True, exist_ok=True)
        with args.log.open("a", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            if new:
                writer.writerow(LOG)
            writer.writerow(
                [
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    args.name,
                    len(a),
                    len(b),
                    len(only_a),
                    len(only_b),
                    len(different),
                    verdict,
                ]
            )
    print(f"Verdict: {verdict}")
    sys.exit(code)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest="mode", required=True)
    sql = modes.add_parser("sql", help="print the SQL for one step")
    sql.add_argument("step", choices=["totals", "keys", "rows", "values"])
    sql.add_argument("--a", required=True, type=table)
    sql.add_argument("--b", required=True, type=table)
    for option in ("--key", "--sum", "--slice", "--compare"):
        sql.add_argument(option, type=pairs, default=[], metavar="COL,COL")
    sql.add_argument("--where", help="filter for both sides")
    sql.add_argument("--where-a", help="extra filter for side a")
    sql.add_argument("--where-b", help="extra filter for side b")
    sql.add_argument(
        "--tolerance", action="append", default=[], metavar="COL=LIMIT", help="such as amount=0.01 or amount=0.5%%"
    )
    files = modes.add_parser("compare", help="compare two CSV files")
    files.add_argument("a", type=Path)
    files.add_argument("b", type=Path)
    files.add_argument("--key", type=pairs, required=True, metavar="COL,COL")
    files.add_argument("--rename", type=pairs, default=[], metavar="A:B,A:B")
    files.add_argument(
        "--tolerance", action="append", default=[], metavar="COL=LIMIT", help="such as amount=0.01 or amount=0.5%%"
    )
    files.add_argument("--show", type=int, default=5, help="most keys to print per finding")
    files.add_argument("--log", type=Path, help="CSV file to add the result to")
    files.add_argument("--name", default="", help="name of this check in the log")
    args = parser.parse_args()
    if args.mode == "compare":
        if args.log and not args.name:
            parser.error("--log needs --name")
        compare(args)
    if args.step != "totals" and not args.key:
        parser.error(f"{args.step} needs --key")
    if args.step == "values" and not args.compare:
        parser.error("values needs --compare")
    print(build_sql(args))


if __name__ == "__main__":
    main()
