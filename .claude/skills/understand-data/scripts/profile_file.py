#!/usr/bin/env python3
"""Profile a CSV, TSV, JSON or JSON Lines file using only the standard library.

    profile_file.py data.csv --key order_id,line_no --mask customer_name

Nested JSON objects become parent.child columns; lists are kept whole as one value.
Columns whose names suggest personal data are masked automatically.
Distinct counts stop at 100,000 per column and are then shown with a +.
"""

import argparse
import csv
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

CAP = 100_000
MISSING = {"", "null", "none", "na", "n/a", "nan", "-", "?"}
PERSONAL = re.compile(
    r"e?mail|phone|mobile|(first|last|full|customer|contact|user)_?name|address|birth|dob|ssn|passport|"
    r"national_?id|iban|card_?(no|num)|password|token|secret",
    re.I,
)
NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")


def flatten(row, prefix=""):
    """Turn nested objects into dotted columns, with every value as text."""
    flat = {}
    for name, value in row.items():
        if isinstance(value, dict) and value:
            flat.update(flatten(value, f"{prefix}{name}."))
        else:
            flat[prefix + name] = "" if value is None else value if isinstance(value, str) else json.dumps(value)
    return flat


def kind(value):
    if value[:1] == "[" and value[-1:] == "]":
        return "list"
    if re.fullmatch(r"0\d+", value):
        return "leading-zero code"
    if NUMBER.fullmatch(value):
        return "number"
    if value.lower() in ("true", "false"):
        return "bool"
    if re.match(r"\d{4}-\d\d-\d\d", value):
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
            return "date"
        except ValueError:
            return "invalid date"
    if re.fullmatch(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}", value):
        return "ambiguous date"
    return "text"


class Column:
    def __init__(self):
        self.missing, self.padded, self.kinds, self.values, self.full = 0, 0, Counter(), Counter(), False
        self.low = self.high = None

    def add(self, raw):
        value = raw.strip()
        if value.lower() in MISSING:
            self.missing += 1
            return
        self.padded += value != raw
        found = kind(value)
        self.kinds[found] += 1
        if value in self.values or len(self.values) < CAP:
            self.values[value] += 1
        else:
            self.full = True
        if found in ("number", "date"):
            item = (found, float(value) if found == "number" else value, value)
            self.low = min(self.low or item, item)
            self.high = max(self.high or item, item)


def read_rows(path, encoding, delimiter):
    """Yield (row dict, problem). Problem is set for malformed rows."""
    with path.open(encoding=encoding, newline="") as handle:
        if path.suffix.lower() == ".json":
            try:
                data = json.load(handle)
            except ValueError as error:
                raise SystemExit(
                    f"Not valid JSON: {error}. If it has one object per line, rename it to .jsonl."
                ) from None
            for row in data if isinstance(data, list) else [data]:
                yield (flatten(row), None) if isinstance(row, dict) else (None, "not a JSON object")
            return
        if path.suffix.lower() in (".jsonl", ".ndjson"):
            for line in handle:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    row = None
                if not isinstance(row, dict):
                    yield None, "not a JSON object"
                    continue
                yield flatten(row), None
            return
        reader = csv.reader(handle, delimiter=delimiter)
        header = next(reader, [])
        if len(set(header)) != len(header):
            raise SystemExit("The header has repeated column names, so columns can't be told apart.")
        for row in reader:
            if not row:
                continue
            yield (
                (dict(zip(header, row, strict=True)), None)
                if len(row) == len(header)
                else (None, "wrong number of columns")
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("--key", default="", help="comma-separated columns that should be unique together")
    parser.add_argument("--mask", default="", help="comma-separated columns whose values must not be shown")
    parser.add_argument("--delimiter")
    parser.add_argument("--encoding")
    parser.add_argument("--max-rows", type=int, help="stop after this many rows")
    args = parser.parse_args()
    if args.file.suffix.lower() not in (".csv", ".tsv", ".txt", ".json", ".jsonl", ".ndjson"):
        parser.error(
            "supported: .csv, .tsv, .txt, .json, .jsonl, .ndjson; for a folder of documents use profile_folder.py"
        )

    encoding = args.encoding
    if not encoding:
        encoding = "utf-8-sig"
        try:
            with args.file.open(encoding=encoding) as handle:
                while handle.read(1 << 20):
                    pass
        except UnicodeDecodeError:
            encoding = "cp1252"
            print("Warning: not valid UTF-8, so read as cp1252 with a guess. Confirm the encoding.")
    delimiter = args.delimiter
    if not delimiter:
        with args.file.open(encoding=encoding, errors="replace") as handle:
            first = handle.readline()
        delimiter = max(",;\t|", key=first.count)

    keys = [k.strip() for k in args.key.split(",") if k.strip()]
    hidden = {m.strip() for m in args.mask.split(",")}
    columns, problems, seen_rows, seen_keys = {}, Counter(), set(), set()
    rows = copies = key_copies = key_missing = 0
    partial = False
    for row, problem in read_rows(args.file, encoding, delimiter):
        if args.max_rows and rows >= args.max_rows:
            partial = True
            break
        rows += 1
        if problem:
            problems[problem] += 1
            continue
        for name in [n for n in row if n not in columns]:
            columns[name] = Column()
            columns[name].missing = rows - 1 - sum(problems.values())
        for name, column in columns.items():
            column.add(row.get(name, ""))
        mark = hash(tuple(sorted(row.items())))
        copies += mark in seen_rows
        seen_rows.add(mark)
        if keys:
            if unknown := [k for k in keys if k not in row and k not in columns]:
                parser.error(f"key column not found: {', '.join(unknown)}")
            value = tuple(row.get(k, "").strip() for k in keys)
            key_missing += any(v.lower() in MISSING for v in value)
            key_copies += value in seen_keys
            seen_keys.add(value)

    good = rows - sum(problems.values())
    print(f"File: {args.file.name}  encoding: {encoding}  rows: {rows}{' (stopped early)' if partial else ''}")
    print(f"Malformed rows: {dict(problems) or 0}   Exact duplicate rows: {copies}")
    if keys:
        print(f"Key ({', '.join(keys)}): {key_copies} repeated rows, {key_missing} with a missing part")
    print("\n| Column | Missing % | Distinct | Kinds found | Lowest | Highest | Most common | Notes |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for name in columns:
        c = columns[name]
        mask = name in hidden or bool(PERSONAL.search(name))
        notes = []
        if len(c.kinds) > 1:
            notes.append("mixed kinds")
        if c.padded:
            notes.append(f"{c.padded} with outer spaces")
        if good and len(c.values) == 1 and not c.missing:
            notes.append("constant")
        if mask:
            notes.append("masked")
        common = "; ".join(f"{v[:30]} ({n})" for v, n in c.values.most_common(3))
        cells = [
            name,
            f"{100 * c.missing / good:.1f}" if good else "",
            f"{len(c.values)}{'+' if c.full else ''}",
            ", ".join(f"{k} {n}" for k, n in c.kinds.most_common()),
            "" if mask or not c.low else c.low[2],
            "" if mask or not c.high else c.high[2],
            "" if mask else common,
            ", ".join(notes),
        ]
        print("| " + " | ".join(str(x).replace("|", "\\|").replace("\n", " ") for x in cells) + " |")


if __name__ == "__main__":
    main()
