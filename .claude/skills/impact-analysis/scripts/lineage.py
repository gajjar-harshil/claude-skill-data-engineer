#!/usr/bin/env python3
"""Find what a table is built from and what depends on it, by reading the project's code.

    lineage.py fct_orders                 upstream and downstream of a table
    lineage.py fct_orders --column status also list lines downstream that mention a column
    lineage.py --all                      every table with its direct sources

It reads SQL (including dbt ref and source) and table reads in Python. It can't see
names built at run time, dashboards, or users' own queries: check those separately.
"""

import argparse
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

SKIP = {
    ".git",
    ".claude",
    "target",
    "dbt_packages",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    "data-docs",
    "site-packages",
}
NAME = r"[\"`\[]?[A-Za-z_][\w$]*[\"`\]]?(?:\s*\.\s*[\"`\[]?[A-Za-z_][\w$-]*[\"`\]]?)*"
NOT_TABLES = {"select", "unnest", "lateral", "values", "table", "generate_series", "flatten", "set", "the", "where"}


def clean(name):
    """Return the last part of a table name in lower case, without quotes."""
    return re.sub(r"[\"`\[\]\s]", "", name).split(".")[-1].lower()


def blank(text, pattern):
    """Remove comments but keep the line numbers."""
    return re.sub(pattern, lambda m: re.sub(r"[^\n]", " ", m[0]), text, flags=re.S)


def read_sql(path, text):
    """Return ({targets}, [(source, line)])."""
    text = blank(text, r"/\*.*?\*/|\{#.*?#\}|--[^\n]*")
    ctes = {
        clean(m[1])
        for m in re.finditer(
            r"(?:\bwith(?:\s+recursive)?|,)\s+("
            + NAME
            + r")\s*(?:\([^)]*\)\s*)?as\s*(?:not\s+materialized\s*|materialized\s*)?\(",
            text,
            re.I,
        )
    }
    targets = {
        clean(m[1])
        for m in re.finditer(
            r"\b(?:create\s+(?:or\s+replace\s+)?(?:transient\s+|temporary\s+|temp\s+|materialized\s+|dynamic\s+|external\s+)*(?:table|view)"
            r"(?:\s+if\s+not\s+exists)?|insert\s+(?:into|overwrite)(?:\s+table)?|merge\s+into)\s+(" + NAME + ")",
            text,
            re.I,
        )
    }
    sources = []
    for m in re.finditer(
        r"\bref\(\s*['\"][^'\"]+['\"]\s*(?:,\s*['\"]([^'\"]+)['\"])?|\bsource\(\s*['\"][^'\"]+['\"]\s*,\s*['\"]([^'\"]+)['\"]",
        text,
    ):
        name = m[1] or m[2] or re.search(r"['\"]([^'\"]+)", m[0])[1]
        sources.append((clean(name), text.count("\n", 0, m.start()) + 1))
    is_dbt = bool(sources) or "{{" in text
    for m in re.finditer(r"\b(?:from|join|using)\s+(" + NAME + r")(?!\s*\()", text, re.I):
        name = clean(m[1])
        if name not in ctes | NOT_TABLES:
            sources.append((name, text.count("\n", 0, m.start(1)) + 1))
    if not targets and (is_dbt or "models" in path.parts or re.match(r"\s*(with|select)\b", text, re.I)):
        targets = {path.stem.lower()}
    return targets, [(s, n) for s, n in sources if s not in targets]


def read_python(text):
    sources, targets = [], set()
    for number, line in enumerate(text.splitlines(), 1):
        line = re.sub(r"(^|\s)#.*", "", line)
        for m in re.finditer(
            r"(?:\.table|read_sql_table|read_gbq|DeltaTable\.forName)\(\s*(?:spark\s*,\s*)?['\"]([\w.$-]+)['\"]", line
        ):
            sources.append((clean(m[1]), number))
        for m in re.finditer(r"(?:saveAsTable|insertInto|to_sql|writeTo)\(\s*['\"]([\w.$-]+)['\"]", line):
            targets.add(clean(m[1]))
    return targets, sources


def scan(root):
    edges, built = defaultdict(list), defaultdict(set)
    texts = {}
    for folder, folders, files in os.walk(root):
        folders[:] = sorted(d for d in folders if d not in SKIP)
        for name in sorted(files):
            path = Path(folder, name)
            if (
                path.suffix not in (".sql", ".py", ".yml", ".yaml")
                or path.is_symlink()
                or path.stat().st_size > 2_000_000
            ):
                continue
            text = path.read_text(errors="ignore")
            relative = path.relative_to(root)
            texts[relative] = text
            if path.suffix not in (".sql", ".py"):
                continue
            targets, sources = read_sql(relative, text) if path.suffix == ".sql" else read_python(text)
            for target in targets or ({f"file:{relative}"} if sources else set()):
                built[target].add(relative)
                for source, line in sources:
                    if source != target:
                        edges[target].append((source, f"{relative}:{line}"))
    return edges, built, texts


def walk(start, graph):
    """Yield (distance, name, via, place), nearest first, each name once."""
    seen, level, distance = {start}, [start], 1
    while level:
        following = []
        for name in level:
            for other, place in graph.get(name, []):
                if other not in seen:
                    seen.add(other)
                    following.append(other)
                    yield distance, other, name, place
        level, distance = following, distance + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("table", nargs="?")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--column")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    if bool(args.table) == args.all:
        parser.error("give a table, or --all")
    up, built, texts = scan(args.root)
    down = defaultdict(list)
    for target, sources in up.items():
        for source, place in sources:
            down[source].append((target, place))
    if args.all:
        print("| Table | Built in | Direct sources |\n| --- | --- | --- |")
        for name in sorted(built):
            print(
                f"| {name} | {', '.join(map(str, sorted(built[name])))} | {', '.join(sorted({s for s, _ in up.get(name, [])})) or 'none found'} |"
            )
        return
    table = clean(args.table)
    if table not in built and table not in down:
        sys.exit(
            f"{table} isn't built or read by any code found. Check the name, or it may be used only outside this project."
        )
    print(
        f"# {table}\nBuilt in: {', '.join(map(str, sorted(built.get(table, [])))) or 'not built here, so it is a source'}"
    )
    duplicates = len(built.get(table, [])) > 1
    if duplicates:
        print(
            "Note: several files build a table with this name. Names are matched without schema, so check which is meant."
        )
    affected = set()
    for title, graph in (("Upstream", up), ("Downstream", down)):
        rows = list(walk(table, graph))
        print(f"\n## {title}: {len(rows)}\n| Steps away | Table | Through | Where |\n| --- | --- | --- | --- |")
        for distance, name, via, place in rows:
            print(f"| {distance} | {name} | {via} | {place} |")
            if title == "Downstream":
                affected.add(name)
    files = {f for name in affected | {table} for f in built.get(name, [])} | {
        Path(place.rsplit(":", 1)[0]) for _, place in down.get(table, [])
    }
    if args.column:
        print(f"\n## Lines that mention {args.column}")
        pattern = re.compile(rf"(?<![\w$]){re.escape(args.column)}(?![\w$])", re.I)
        for path in sorted(files):
            for number, line in enumerate(texts[path].splitlines(), 1):
                if pattern.search(line):
                    print(f"- {path}:{number}: {line.strip()[:140]}")
        stars = [str(p) for p in sorted(files) if re.search(r"\bselect\s+(\w+\.)?\*", texts[p], re.I)]
        if stars:
            print(f"SELECT * hides use of this column in: {', '.join(stars)}")
    word = re.compile(rf"(?<![\w$]){re.escape(table)}(?![\w$])", re.I)
    mentions = [str(p) for p, text in sorted(texts.items()) if p not in files and word.search(text)]
    print(
        f"\n## Also mentioned in (tests, settings, schedules)\n{chr(10).join('- ' + m for m in mentions) or 'nothing found'}"
    )


if __name__ == "__main__":
    main()
