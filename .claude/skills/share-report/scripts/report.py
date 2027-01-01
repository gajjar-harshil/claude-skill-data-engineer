#!/usr/bin/env python3
"""Turn Markdown into self-contained web pages with one shared look.

    report.py page findings.md --out report.html
    report.py site --out data-docs        pages for knowledge/, contracts/ and docs/

Pages work offline and load nothing from the network. HTML in the source is shown as text.
Words such as PASS, WARN, FAIL, SAFE, CARE and STOP alone in a table cell become coloured labels.
"""

import argparse
import csv
import html
import re
import sys
from datetime import date
from pathlib import Path

STYLE = """
:root{--bg:#fafaf8;--card:#fff;--ink:#1d2326;--soft:#5a656b;--line:#dfe3e2;--accent:#0b6e69;--good:#1b7340;--warn:#8a5a00;--bad:#b3261e}
@media(prefers-color-scheme:dark){:root{--bg:#14181a;--card:#1c2225;--ink:#e6eaea;--soft:#9fabb0;--line:#313a3e;--accent:#5cc2bb;--good:#6fcf97;--warn:#e5b454;--bad:#ff8a80}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,sans-serif}
main{max-width:960px;margin:0 auto;padding:32px 16px 64px}h1{font-size:2rem;line-height:1.2;margin:0 0 4px}h2{margin:40px 0 8px;padding-top:16px;border-top:1px solid var(--line);font-size:1.35rem}
h3{margin:24px 0 4px;font-size:1.1rem}a{color:var(--accent)}.meta,nav{color:var(--soft);font-size:.9rem}nav a{margin-right:14px;display:inline-block}
.wrap{overflow-x:auto;margin:12px 0}table{border-collapse:collapse;width:100%;background:var(--card);font-size:.92rem}th,td{border:1px solid var(--line);padding:7px 10px;text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{color:var(--soft);font-weight:600}code{font:0.9em ui-monospace,monospace;background:var(--card);border:1px solid var(--line);border-radius:3px;padding:0 4px}
pre{background:var(--card);border:1px solid var(--line);padding:12px;overflow-x:auto}pre code{border:0;padding:0}blockquote{margin:12px 0;padding:4px 16px;border-left:3px solid var(--accent)}
.good,.warn,.bad{font-weight:700}.good{color:var(--good)}.warn{color:var(--warn)}.bad{color:var(--bad)}@media print{body{background:#fff}nav{display:none}}
"""
LABELS = {
    **dict.fromkeys("PASS SAFE OK HEALTHY DONE APPROVED".split(), "good"),
    **dict.fromkeys("WARN CARE LATE OPEN ASSUMED".split(), "warn"),
    **dict.fromkeys("FAIL STOP HIGH BLOCKED GAP".split(), "bad"),
}


def inline(text, rename=lambda link: link):
    parts = []
    for i, piece in enumerate(re.split(r"`([^`]+)`", text)):
        if i % 2:
            parts.append(f"<code>{html.escape(piece)}</code>")
            continue
        piece = html.escape(piece)

        def link(match):
            target = html.unescape(match[2])
            if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I) and not re.match(r"(https?|mailto):", target, re.I):
                return match[1]
            return f'<a href="{html.escape(rename(target))}">{match[1]}</a>'

        piece = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, piece)
        parts.append(re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", piece))
    return "".join(parts)


def cells(line):
    return [
        c.strip().replace("\\|", "|")
        for c in re.split(r"(?<!\\)\|", line.strip().strip("|") if not line.strip().endswith("\\|") else line.strip())
    ]


def grid(header, rows, rename=lambda link: link):
    def cell(text):
        label = LABELS.get(text.strip("* "))
        return (
            f'<td><span class="{label}">{html.escape(text.strip("* "))}</span></td>'
            if label
            else f"<td>{inline(text, rename)}</td>"
        )

    head = "".join(f"<th>{inline(h, rename)}</th>" for h in header)
    body = "".join("<tr>" + "".join(cell(c) for c in row) + "</tr>" for row in rows)
    return f'<div class="wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def convert(text, rename=lambda link: link):
    """Return (title, body, [(anchor, heading)]). Covers the Markdown that the toolkit writes."""
    title, out, heads = None, [], []
    lines = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S).splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            end = next((n for n in range(i + 1, len(lines)) if lines[n].startswith("```")), len(lines))
            out.append(f"<pre><code>{html.escape(chr(10).join(lines[i + 1 : end]))}</code></pre>")
            i = end + 1
        elif match := re.match(r"(#{1,4})\s+(.*)", line):
            if len(match[1]) == 1 and title is None:
                title = re.sub(r"[`*]", "", match[2])
            else:
                level, anchor = max(2, len(match[1])), f"s{len(heads) + 1}"
                out.append(f'<h{level} id="{anchor}">{inline(match[2], rename)}</h{level}>')
                heads.append((anchor if level == 2 else "", re.sub(r"[`*]", "", match[2])))
            i += 1
        elif (
            line.lstrip().startswith("|") and i + 1 < len(lines) and re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", lines[i + 1])
        ):
            end = i + 2
            while end < len(lines) and lines[end].lstrip().startswith("|"):
                end += 1
            out.append(grid(cells(line), [cells(x) for x in lines[i + 2 : end]], rename))
            i = end
        elif match := re.match(r"\s*([-*]|\d+\.)\s+", line):
            tag = "ol" if match[1][0].isdigit() else "ul"
            items = []
            while i < len(lines) and (found := re.match(r"\s*([-*]|\d+\.)\s+(.*)", lines[i])):
                items.append(f"<li>{inline(found[2], rename)}</li>")
                i += 1
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
        elif line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i][1:].strip())
                i += 1
            out.append(f"<blockquote>{inline(' '.join(quote), rename)}</blockquote>")
        elif line.strip():
            block = []
            while (
                i < len(lines)
                and lines[i].strip()
                and not re.match(r"(#{1,4}\s|```|\s*([-*]|\d+\.)\s|>|\s*\|)", lines[i])
            ):
                block.append(lines[i].strip())
                i += 1
            if not block:
                block.append(line.strip())
                i += 1
            out.append(f"<p>{inline(' '.join(block), rename)}</p>")
        else:
            i += 1
    return title, "\n".join(out), heads


def wrap(title, body, nav=""):
    return (
        f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title><style>{STYLE}</style></head><body><main>{nav}<h1>{html.escape(title)}</h1>"
        f'<p class="meta">Generated {date.today().isoformat()}</p>{body}</main></body></html>\n'
    )


def page(source, out):
    title, body, heads = convert(source.read_text(encoding="utf-8"))
    links = "".join(f'<a href="#{anchor}">{html.escape(name)}</a>' for anchor, name in heads if anchor)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        wrap(title or source.stem, (f"<nav>{links}</nav>" if links.count("<a") > 2 else "") + body), encoding="utf-8"
    )
    print(f"Wrote {out}")


def site(root, out):
    if out.exists() and any(out.iterdir()) and not (out / ".data-docs").is_file():
        sys.exit(f"{out} isn't empty and wasn't made by this script. Choose another folder.")
    sources = [
        p
        for folder in ("knowledge", "contracts", "docs")
        for p in sorted((root / folder).rglob("*"))
        if p.suffix in (".md", ".csv", ".yml", ".yaml")
        and p.is_file()
        and not p.is_symlink()
        and out.resolve() not in p.resolve().parents
    ]
    if not sources:
        sys.exit("Nothing to publish in knowledge/, contracts/ or docs/.")
    groups = {}
    for path in sources:
        relative = path.relative_to(root)
        target = out / (str(relative) + ".html")
        target.parent.mkdir(parents=True, exist_ok=True)
        text = path.read_text(encoding="utf-8", errors="replace")
        title = None
        if path.suffix == ".md":
            title, body, _ = convert(
                text, lambda link: re.sub(r"\.(md|csv|ya?ml)(?=$|#)", r".\1.html", link) if ":" not in link else link
            )
        elif path.suffix == ".csv":
            rows = list(csv.reader(text.splitlines()))
            body = grid(rows[0], rows[1:]) if rows else ""
        else:
            body = f"<pre><code>{html.escape(text)}</code></pre>"
        if path.suffix == ".md" and not title:
            found = re.search(r"(?m)^title:\s*(.+)$", text)
            title = found[1] if found else None
        title = title or path.stem.replace("-", " ").replace("_", " ")
        home = "../" * (len(relative.parts) - 1) + "index.html"
        target.write_text(wrap(title, body, f'<nav><a href="{home}">All pages</a></nav>'), encoding="utf-8")
        groups.setdefault(str(relative.parent), []).append((title, str(relative) + ".html"))
    body = "".join(
        f"<h2>{html.escape(name)}</h2><ul>"
        + "".join(f'<li><a href="{html.escape(link)}">{html.escape(title)}</a></li>' for title, link in sorted(items))
        + "</ul>"
        for name, items in sorted(groups.items())
    )
    (out / "index.html").write_text(wrap("Data documentation", body), encoding="utf-8")
    (out / ".data-docs").write_text("generated by report.py\n")
    print(f"Wrote {len(sources)} pages. Open {out / 'index.html'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("page")
    p.add_argument("source", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("site")
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--out", type=Path, default=Path("data-docs"))
    args = parser.parse_args()
    page(args.source, args.out) if args.action == "page" else site(args.root, args.out)


if __name__ == "__main__":
    main()
