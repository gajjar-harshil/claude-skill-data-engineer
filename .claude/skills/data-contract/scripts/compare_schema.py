#!/usr/bin/env python3
"""Show whether a new set of columns would break those who use the old one. No contract needed.

    compare_schema.py --old "order_id:int,status:varchar(20)" --new "order_id:bigint,status:varchar(10),note:text"

Exits with an error when a change is breaking. It sees names, types and order only,
so a change of meaning, unit, grain or values needs a person.
"""

import argparse
import re
import sys

ALIASES = {
    "integer": "int",
    "int4": "int",
    "int8": "bigint",
    "int64": "bigint",
    "int2": "smallint",
    "string": "varchar",
    "text": "varchar",
    "character varying": "varchar",
    "numeric": "decimal",
    "number": "decimal",
    "bool": "boolean",
    "float8": "double",
    "float64": "double",
    "double precision": "double",
    "float4": "float",
    "real": "float",
}
WIDER = [["tinyint", "smallint", "int", "bigint"], ["float", "double"]]


def parse(text):
    columns = {}
    for item in re.split(r",(?![^(]*\))", text):
        name, sign, kind = item.strip().partition(":")
        match = re.fullmatch(r"([a-z_0-9 ]+?)\s*(?:\(([\d, ]+)\))?", kind.strip().lower())
        if not name.strip() or not sign or not match:
            raise argparse.ArgumentTypeError(f"use name:type, not '{item.strip()}'")
        if name.strip().lower() in columns:
            raise argparse.ArgumentTypeError(f"{name.strip()} is listed twice")
        size = [int(part) for part in match[2].split(",")] if match[2] else []
        columns[name.strip().lower()] = (ALIASES.get(match[1], match[1]), size, kind.strip())
    return columns


def judge(old, new):
    """Return 'same', 'wider' or 'breaking' for a change of type."""
    (a, size_a, _), (b, size_b, _) = old, new
    if (a, size_a) == (b, size_b):
        return "same"
    if a == b == "varchar":
        return "wider" if not size_b or size_a and size_b[0] >= size_a[0] else "breaking"
    if a == b == "decimal" and size_a and size_b:
        scale_a, scale_b = (size[1] if len(size) > 1 else 0 for size in (size_a, size_b))
        return "wider" if scale_b >= scale_a and size_b[0] - scale_b >= size_a[0] - scale_a else "breaking"
    return "wider" if any(a in row and b in row and row.index(b) > row.index(a) for row in WIDER) else "breaking"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--old", type=parse, required=True, help="columns in use now, in order")
    parser.add_argument("--new", type=parse, required=True, help="columns after the change, in order")
    args = parser.parse_args()
    breaking, check = [], []
    for name, column in args.old.items():
        if name not in args.new:
            breaking.append(f"{name}: removed or renamed")
            continue
        result = judge(column, args.new[name])
        if result != "same":
            (breaking if result == "breaking" else check).append(
                f"{name}: {column[2]} to {args.new[name][2]}"
                + (" is wider; check typed code, files and extracts" if result == "wider" else "")
            )
    kept = [name for name in args.new if name in args.old]
    if kept != [name for name in args.old if name in args.new] or list(args.new)[: len(kept)] != kept:
        check.append(
            "column order changed or a column was added in the middle; breaks files and inserts that go by position"
        )
    added = [name for name in args.new if name not in args.old]
    if added:
        check.append(f"added: {', '.join(added)}; check uses of SELECT * and unions")
    if check:
        print("Check:\n" + "\n".join(f"- {item}" for item in check))
    if breaking:
        sys.exit("Breaking:\n" + "\n".join(f"- {item}" for item in breaking))
    print("Nothing breaking in names or types. Meaning, unit, grain and values still need a person.")


if __name__ == "__main__":
    main()
