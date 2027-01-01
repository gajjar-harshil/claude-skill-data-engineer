#!/usr/bin/env python3
"""Check a data contract, compare it with real columns, or find breaking changes.

    check_contract.py contracts/orders.yml
    check_contract.py contracts/orders.yml --columns "order_id:bigint,status:varchar"
    check_contract.py contracts/orders.yml --previous old_orders.yml

Needs PyYAML. It can't detect a change of meaning: review descriptions yourself.
"""

import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("This needs PyYAML (python3 -m pip install pyyaml).")

REQUIRED = [
    "dataset",
    "version",
    "status",
    "description",
    "owner",
    "consumers",
    "grain",
    "key",
    "columns",
    "freshness_hours",
    "change_notice_days",
]
CLASSES = {"public", "internal", "confidential", "personal", "restricted"}
ALIASES = {
    "integer": "int",
    "int4": "int",
    "int8": "bigint",
    "int64": "bigint",
    "string": "varchar",
    "text": "varchar",
    "character varying": "varchar",
    "numeric": "decimal",
    "number": "decimal",
    "bool": "boolean",
    "float8": "double",
    "float64": "double",
    "double precision": "double",
}


def kind(name):
    """Normalise spelling of a type, keeping its length or precision."""
    match = re.match(r"\s*([a-z_0-9 ]+?)\s*(\(.*\))?\s*$", str(name).lower())
    base, detail = (match[1], match[2] or "") if match else (str(name).lower(), "")
    return ALIASES.get(base, base) + detail.replace(" ", "")


def load(path):
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        sys.exit(f"{path} is not valid YAML: {error}")
    if not isinstance(data, dict):
        sys.exit(f"{path} is not a contract.")
    return data


def version(contract):
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(contract.get("version", "")))
    return tuple(map(int, match.groups())) if match else None


def columns(contract):
    return {str(c.get("name", "")).lower(): c for c in contract.get("columns") or [] if isinstance(c, dict)}


def keys(contract):
    key = contract.get("key") or []
    return [str(k).lower() for k in (key if isinstance(key, list) else [key])]


def validate(contract):
    errors = [f"{name} is missing" for name in REQUIRED if contract.get(name) in (None, "", [])]
    if contract.get("version") is not None and not version(contract):
        errors.append("version must look like 1.0.0")
    if contract.get("status") not in ("draft", "active", "retired"):
        errors.append("status must be draft, active or retired")
    listed = contract.get("columns") if isinstance(contract.get("columns"), list) else []
    found = columns(contract)
    if len(found) != len(listed):
        errors.append("columns must each have a different name")
    for name, column in found.items():
        errors += [
            f"{name}: {field} is missing"
            for field in ("type", "description", "classification")
            if not column.get(field)
        ]
        if not isinstance(column.get("required"), bool):
            errors.append(f"{name}: required must be true or false")
        if column.get("classification") and column["classification"] not in CLASSES:
            errors.append(f"{name}: unknown classification '{column['classification']}'")
    for name in keys(contract):
        if name not in found:
            errors.append(f"key column {name} isn't listed")
        elif found[name].get("required") is not True:
            errors.append(f"key column {name} must be required")
    return errors


def compare_data(contract, text):
    real = {}
    for item in re.split(r",(?![^(]*\))", text):
        name, _, kind_name = item.strip().partition(":")
        real[name.strip().lower()] = kind_name.strip()
    errors, notes = [], []
    for name, column in columns(contract).items():
        if name not in real:
            errors.append(f"{name}: in the contract but not in the data")
        elif real[name] and kind(real[name]) != kind(column.get("type")):
            errors.append(f"{name}: contract says {column.get('type')}, data has {real[name]}")
    notes += [f"{name}: in the data but not in the contract" for name in real if name not in columns(contract)]
    return errors, notes


def number(value):
    return value if isinstance(value, (int, float)) else None


def compare_versions(old, new):
    breaking, additive = [], []
    before, after = columns(old), columns(new)
    for name, column in before.items():
        if name not in after:
            breaking.append(f"{name}: removed or renamed")
            continue
        now = after[name]
        if kind(column.get("type")) != kind(now.get("type")):
            breaking.append(f"{name}: type changed from {column.get('type')} to {now.get('type')}")
        if column.get("required") is True and now.get("required") is not True:
            breaking.append(f"{name}: may now be empty")
        was, allowed = column.get("allowed"), now.get("allowed")
        if was and (not allowed or set(map(str, allowed)) - set(map(str, was))):
            breaking.append(f"{name}: consumers may see new values")
        if column.get("description") != now.get("description"):
            additive.append(f"{name}: description changed. If the meaning changed, this is breaking")
    additive += [f"{name}: new column" for name in after if name not in before]
    if keys(old) != keys(new):
        breaking.append("key changed")
    if old.get("grain") != new.get("grain"):
        breaking.append("grain changed")
    for field, worse in (("freshness_hours", "higher"), ("change_notice_days", "lower")):
        a, b = number(old.get(field)), number(new.get(field))
        if a is not None and b is not None and a != b:
            weaker = b > a if worse == "higher" else b < a
            (breaking if weaker else additive).append(f"{field}: {a} to {b}")
    dropped = set(map(str, old.get("quality") or [])) - set(map(str, new.get("quality") or []))
    breaking += [f"quality promise removed or reworded: {rule}" for rule in sorted(dropped)]
    return breaking, additive


def logical(name):
    base = re.sub(r"\(.*", "", kind(name))
    groups = {
        "integer": ("int", "bigint", "smallint", "tinyint"),
        "number": ("decimal", "double", "float", "real"),
        "boolean": ("boolean",),
        "date": ("date",),
        "time": ("time",),
        "array": ("array",),
        "object": ("json", "variant", "struct", "record", "object"),
    }
    if base.startswith(("timestamp", "datetime")):
        return "timestamp"
    return next((group for group, names in groups.items() if base in names), "string")


def to_odcs(contract):
    """Return the contract in the Open Data Contract Standard, version 3.1.0."""
    key = keys(contract)
    properties = []
    for name, column in columns(contract).items():
        item = {
            "name": column["name"],
            "logicalType": logical(column["type"]),
            "physicalType": str(column["type"]),
            "required": column["required"],
            "description": column["description"],
            "classification": column["classification"],
        }
        if name in key:
            item.update(primaryKey=True, primaryKeyPosition=key.index(name) + 1)
        if column.get("allowed"):
            item["quality"] = [
                {"type": "text", "description": "Allowed values: " + ", ".join(map(str, column["allowed"]))}
            ]
        properties.append(item)
    table = {
        "name": contract["dataset"],
        "physicalType": "table",
        "description": contract["description"],
        "dataGranularityDescription": contract["grain"],
        "properties": properties,
    }
    if contract.get("quality"):
        table["quality"] = [{"type": "text", "description": str(rule)} for rule in contract["quality"]]
    result = {
        "apiVersion": "v3.1.0",
        "kind": "DataContract",
        "id": contract["dataset"],
        "name": contract["dataset"],
        "version": str(contract["version"]),
        "status": contract["status"],
        "description": {"purpose": contract["description"]},
        "team": {"name": contract["owner"]},
        "schema": [table],
        "slaProperties": [{"property": "latency", "value": contract["freshness_hours"], "unit": "h"}],
        "customProperties": [
            {"property": "changeNoticeDays", "value": contract["change_notice_days"]},
            {"property": "consumers", "value": contract["consumers"]},
        ],
    }
    if contract.get("contact"):
        result["support"] = [{"channel": str(contract["contact"])}]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("contract", type=Path)
    parser.add_argument("--columns", help="real columns as name:type,name:type")
    parser.add_argument("--previous", type=Path, help="the version consumers use now")
    parser.add_argument("--export-odcs", type=Path, help="write it in the Open Data Contract Standard")
    args = parser.parse_args()
    contract = load(args.contract)
    errors, notes = validate(contract), []
    if args.columns:
        more, notes = compare_data(contract, args.columns)
        errors += more
    if args.previous:
        old = load(args.previous)
        breaking, additive = compare_versions(old, contract)
        print("Breaking changes:" + ("".join(f"\n- {x}" for x in breaking) or " none found"))
        print("Other changes:" + ("".join(f"\n- {x}" for x in additive) or " none found"))
        was, now = version(old), version(contract)
        if was and now:
            if breaking and now[0] <= was[0]:
                errors.append(f"breaking changes need a new major version, {was[0] + 1}.0.0")
            elif additive and now <= was:
                errors.append("the contract changed, so its version must increase")
    for note in notes:
        print(f"Note: {note}")
    if errors:
        sys.exit("Fix:\n" + "\n".join(f"- {error}" for error in errors))
    print("Contract is valid.")
    if args.export_odcs:
        args.export_odcs.write_text(
            yaml.safe_dump(to_odcs(contract), sort_keys=False, allow_unicode=True), encoding="utf-8"
        )
        print(f"Wrote {args.export_odcs}")


if __name__ == "__main__":
    main()
