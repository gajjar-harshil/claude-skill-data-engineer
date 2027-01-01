#!/usr/bin/env python3
"""Show which requirements still block a stage.

    check_requirements.py knowledge/requirements/orders.md --stage design

Exits with an error when a needed answer is open, empty, or only assumed
although it is marked as critical with "!".
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

STAGES = ["design", "build", "production"]
STATUSES = {"open", "assumed", "confirmed", "n/a"}
TEMPLATE = Path(__file__).resolve().parent.parent / "requirements.template.md"


def read(path):
    """Return ({id: row}, problems) from the requirement tables."""
    rows, problems = {}, []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not re.match(r"\|\s*[A-Z]+\d+\s*\|", line):
            continue
        cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        name = cells[0]
        if len(cells) != 6:
            problems.append(f"{name}: expected 6 cells, found {len(cells)}. Write | inside an answer as \\|")
            continue
        _, question, needed, answer, status, source = cells
        if name in rows:
            problems.append(f"{name}: listed twice")
        if needed.rstrip("!") not in STAGES or status.lower() not in STATUSES:
            problems.append(f"{name}: unknown stage '{needed}' or status '{status}'")
            continue
        rows[name] = {
            "question": question,
            "stage": needed.rstrip("!"),
            "critical": needed.endswith("!"),
            "answer": answer,
            "status": status.lower(),
            "source": source,
        }
    return rows, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("--stage", required=True, choices=STAGES)
    args = parser.parse_args()
    rows, problems = read(args.file)
    for name, standard in read(TEMPLATE)[0].items():
        if name not in rows:
            if not any(p.startswith(f"{name}:") for p in problems):
                problems.append(f"{name}: removed. Put it back and mark it n/a with a reason: {standard['question']}")
        elif (rows[name]["stage"], rows[name]["critical"]) != (standard["stage"], standard["critical"]):
            problems.append(f"{name}: 'Needed by' was changed from the template")
    reached = STAGES[: STAGES.index(args.stage) + 1]
    needed = {name: row for name, row in rows.items() if row["stage"] in reached}
    blocking = []
    for name, row in needed.items():
        if row["status"] == "open":
            reason = "open"
        elif not row["answer"]:
            reason = f"marked {row['status']} without an answer or reason"
        elif row["critical"] and row["status"] == "assumed":
            reason = "critical, so it must be confirmed"
        else:
            continue
        blocking.append(f"{name} ({reason}): {row['question']}" + (f" [{row['source']}]" if row["source"] else ""))
    counts = Counter(row["status"] for row in needed.values())
    print(f"Needed for {args.stage}: {len(needed)}. " + ", ".join(f"{k} {n}" for k, n in counts.most_common()))
    for name, row in needed.items():
        if row["status"] == "assumed" and row["answer"] and not row["critical"]:
            print(f"Assumed {name}: {row['answer']}")
    if problems or blocking:
        sys.exit("\n".join(["Not ready:"] + [f"- {item}" for item in problems + blocking]))
    print(f"Ready for {args.stage}.")


if __name__ == "__main__":
    main()
