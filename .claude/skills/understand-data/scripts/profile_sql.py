#!/usr/bin/env python3
"""Print read-only profiling SQL for one table. It does not connect to anything.

    profile_sql.py columns  --dialect postgres --table s.t --columns "id:number,status:text,day:date"
    profile_sql.py key      --dialect postgres --table s.t --key id,line_no
    profile_sql.py values   --dialect postgres --table s.t --column status
    profile_sql.py periods  --dialect postgres --table s.t --date day --grain month
    profile_sql.py relation --dialect postgres --table s.t --key cust_id --parent s.c --parent-key id

Column kinds: text, number, date, bool, other.
"""

import argparse
import re

COLUMN = re.compile(r"[A-Za-z_][\w$]*|\"[^\"]+\"|`[^`]+`")
TABLE = re.compile(r"[\w$.\"`-]+|\{\{\s*(ref|source)\([\w\s',.-]+\)\s*\}\}")
KINDS = {"text", "number", "date", "bool", "other"}


def column(name):
    name = name.strip()
    if not COLUMN.fullmatch(name):
        raise argparse.ArgumentTypeError(f"not a column name: {name!r}")
    return name


def column_list(text):
    return [column(name) for name in text.split(",")]


def typed_columns(text):
    result = []
    for item in text.split(","):
        name, _, kind = item.strip().rpartition(":")
        if kind not in KINDS:
            raise argparse.ArgumentTypeError(f"use name:kind, with kind one of {sorted(KINDS)}: {item!r}")
        result.append((column(name), kind))
    return result


def table(name):
    if not TABLE.fullmatch(name):
        raise argparse.ArgumentTypeError(f"not a table name: {name!r}")
    return name


def columns_sql(a):
    text = "string" if a.dialect in ("bigquery", "spark") else "varchar"
    distinct = "approx_count_distinct({})" if a.approx else "count(distinct {})"
    empty = "cast(null as integer)"
    masked = {name.strip('"`').lower() for name in a.mask}
    parts = []
    for name, kind in a.columns:
        plain = name.strip('"`')
        count = "coalesce(sum(case when {} then 1 else 0 end), 0)".format
        show = kind in ("text", "number", "date") and plain.lower() not in masked
        value = f"cast({{}}({name}) as {text})".format if show else f"cast(null as {text})".format
        parts.append(
            f"select '{plain.replace(chr(39), chr(39) * 2)}' as column_name, count(*) as row_count, "
            f"count(*) - count({name}) as null_count, "
            f"{count(f'trim({name}) = ' + chr(39) * 2) if kind == 'text' else empty} as blank_count, "
            f"{count(f'{name} = 0') if kind == 'number' else empty} as zero_count, "
            f"{count(f'{name} < 0') if kind == 'number' else empty} as negative_count, "
            f"{distinct.format(name) if kind != 'other' else empty} as distinct_count, "
            f"{value('min')} as min_value, {value('max')} as max_value\nfrom {a.table}{a.filter}"
        )
    return "\nunion all\n".join(parts)


def key_sql(a):
    keys = ", ".join(a.key)
    nulls = " or ".join(f"{name} is null" for name in a.key)
    return (
        f"select sum(n) as row_count, count(*) as distinct_keys, sum(n) - count(*) as extra_rows,\n"
        f"  coalesce(sum(case when n > 1 then 1 else 0 end), 0) as duplicated_keys, max(n) as most_rows_per_key,\n"
        f"  coalesce(sum(null_rows), 0) as rows_with_null_key\n"
        f"from (select {keys}, count(*) as n, sum(case when {nulls} then 1 else 0 end) as null_rows\n"
        f"  from {a.table}{a.filter} group by {keys}) k"
    )


def values_sql(a):
    return (
        f"select {a.column} as code_value, count(*) as row_count\nfrom {a.table}{a.filter}\n"
        f"group by {a.column}\norder by row_count desc\nlimit {a.limit}"
    )


def periods_sql(a):
    period = (
        f"date_trunc(date({a.date}), {a.grain})" if a.dialect == "bigquery" else f"date_trunc('{a.grain}', {a.date})"
    )
    return f"select {period} as period, count(*) as row_count\nfrom {a.table}{a.filter}\ngroup by 1\norder by 1"


def relation_sql(a):
    if len(a.key) != len(a.parent_key):
        raise SystemExit("--key and --parent-key need the same number of columns")
    child = ", ".join(f"{name} as k{i}" for i, name in enumerate(a.key))
    parent = ", ".join(f"{name} as k{i}" for i, name in enumerate(a.parent_key))
    join = " and ".join(f"c.k{i} = p.k{i}" for i in range(len(a.key)))
    null = " or ".join(f"c.k{i} is null" for i in range(len(a.key)))
    return (
        f"select count(*) as child_rows,\n"
        f"  coalesce(sum(case when {null} then 1 else 0 end), 0) as null_key_rows,\n"
        f"  coalesce(sum(case when p.n is null and not ({null}) then 1 else 0 end), 0) as unmatched_rows,\n"
        f"  coalesce(sum(case when p.n > 1 then 1 else 0 end), 0) as rows_with_several_parents\n"
        f"from (select {child} from {a.table}{a.filter}) c\n"
        f"left join (select {parent}, count(*) as n from {a.parent} group by {', '.join(a.parent_key)}) p on {join}"
    )


def main():
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--dialect", required=True, choices=["postgres", "snowflake", "bigquery", "duckdb", "spark"])
    shared.add_argument("--table", required=True, type=table)
    shared.add_argument("--where", help="filter without the word WHERE; use it to limit large scans")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="part", required=True)
    p = sub.add_parser("columns", parents=[shared])
    p.add_argument("--columns", required=True, type=typed_columns)
    p.add_argument("--mask", type=column_list, default=[], help="columns whose values must not be shown")
    p.add_argument("--approx", action="store_true", help="faster, approximate distinct counts")
    p = sub.add_parser("key", parents=[shared])
    p.add_argument("--key", required=True, type=column_list)
    p = sub.add_parser("values", parents=[shared])
    p.add_argument("--column", required=True, type=column)
    p.add_argument("--limit", type=int, default=50)
    p = sub.add_parser("periods", parents=[shared])
    p.add_argument("--date", required=True, type=column)
    p.add_argument("--grain", default="month", choices=["day", "week", "month", "quarter", "year"])
    p = sub.add_parser("relation", parents=[shared])
    p.add_argument("--key", required=True, type=column_list)
    p.add_argument("--parent", required=True, type=table)
    p.add_argument("--parent-key", required=True, type=column_list)
    args = parser.parse_args()
    if getattr(args, "approx", False) and args.dialect == "postgres":
        parser.error("--approx is not available for postgres")
    args.filter = f"\nwhere {args.where}" if args.where else ""
    print(
        {
            "columns": columns_sql,
            "key": key_sql,
            "values": values_sql,
            "periods": periods_sql,
            "relation": relation_sql,
        }[args.part](args)
    )


if __name__ == "__main__":
    main()
