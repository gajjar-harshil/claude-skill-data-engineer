#!/usr/bin/env python3
"""Profile a folder of unstructured files: documents, text, logs, images, audio, video.

    profile_folder.py ./documents --sample 200

Every file is counted and measured. Content checks run on a random sample.
Counts of possible personal data are shown, never the values. Nothing is modified.
PDF text needs the pdftotext and pdfinfo commands; without them it is reported as unchecked.
"""

import argparse
import hashlib
import html
import os
import random
import re
import shutil
import subprocess
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

MAGIC = [
    (b"%PDF", "pdf"),
    (b"\x89PNG", "png"),
    (b"\xff\xd8\xff", "jpg"),
    (b"GIF8", "gif"),
    (b"PK\x03\x04", "zip"),
    (b"\xd0\xcf\x11\xe0", "old office"),
    (b"ID3", "mp3"),
    (b"OggS", "ogg"),
    (b"fLaC", "flac"),
    (b"\x1f\x8b", "gzip"),
    (b"II*\x00", "tiff"),
    (b"MM\x00*", "tiff"),
    (b"PAR1", "parquet"),
    (b"BM", "bmp"),
    (b"\x1aE\xdf\xa3", "mkv"),
]
SAME = {
    "jpeg": "jpg",
    "tif": "tiff",
    "docx": "zip",
    "xlsx": "zip",
    "pptx": "zip",
    "odt": "zip",
    "epub": "zip",
    "jar": "zip",
    "doc": "old office",
    "xls": "old office",
    "ppt": "old office",
    "msg": "old office",
    "gz": "gzip",
    "tgz": "gzip",
    "webm": "mkv",
    "m4a": "mp4",
    "mov": "mp4",
    "m4v": "mp4",
}
KNOWN = {kind for _, kind in MAGIC} | {"mp4", "wav", "webp", "avi"}
OFFICE = {"docx": r"word/document\.xml", "pptx": r"ppt/slides/slide\d+\.xml", "xlsx": r"xl/sharedStrings\.xml"}
LIMIT = 20_000_000
PERSONAL = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]{2,}"),
    "phone": re.compile(r"(?<![\w.])\+?\d{1,3}[ -]?\(?\d{2,4}\)?[ -]\d{3,4}[ -]?\d{3,4}(?![\w.])"),
    "card number": re.compile(r"(?<!\d)(?:\d[ -]?){13,16}(?!\d)"),
}


def luhn(text):
    digits = [int(d) for d in re.sub(r"\D", "", text)][::-1]
    return sum(d if i % 2 == 0 else sum(divmod(d * 2, 10)) for i, d in enumerate(digits)) % 10 == 0


def real_kind(head):
    for mark, kind in MAGIC:
        if head.startswith(mark):
            return kind
    if head[4:8] == b"ftyp":
        return "mp4"
    if head[:4] == b"RIFF":
        return {b"WAVE": "wav", b"WEBP": "webp", b"AVI ": "avi"}.get(head[8:12])
    return None


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1 << 20):
            value.update(block)
    return value.hexdigest()


def pdf_text(path):
    if not (shutil.which("pdftotext") and shutil.which("pdfinfo")):
        return None, "PDF not checked (pdftotext missing)"
    try:
        info = subprocess.run(["pdfinfo", str(path)], capture_output=True, timeout=30)
        text = subprocess.run(["pdftotext", "-l", "5", str(path), "-"], capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return None, "PDF timed out"
    if info.returncode or text.returncode:
        return None, "PDF locked or damaged"
    content = text.stdout.decode("utf-8", "replace")
    return content, None if len(content.strip()) > 30 else "PDF without a text layer (needs OCR)"


def text_of(path, suffix, kind):
    """Return (text or None, problem or None)."""
    if kind == "pdf":
        return pdf_text(path)
    if suffix in OFFICE:
        try:
            with zipfile.ZipFile(path) as archive:
                parts = [i for i in archive.infolist() if re.fullmatch(OFFICE[suffix], i.filename)]
                if sum(i.file_size for i in parts) > LIMIT:
                    return None, "office file too large to check"
                raw = " ".join(archive.read(i).decode("utf-8", "replace") for i in parts)
        except (zipfile.BadZipFile, RuntimeError, OSError):
            return None, "office file locked or damaged"
        return html.unescape(re.sub(r"<[^>]+>", " ", raw)), None
    if kind:
        return None, None
    with path.open("rb") as handle:
        raw = handle.read(LIMIT)
    if b"\x00" in raw[:4096] and not raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return None, "unknown binary format"
    problem = None
    try:
        text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
    except UnicodeDecodeError as error:
        text = raw.decode("cp1252", "replace")
        if error.start < len(raw) - 4 or len(raw) < LIMIT:
            problem = "text is not UTF-8"
    if suffix in ("html", "htm", "xml"):
        text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", " ", text)))
    return text, problem


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--sample", type=int, default=200, help="files whose content is checked")
    parser.add_argument("--seed", type=int, default=1, help="same seed, same sample")
    args = parser.parse_args()
    if not args.folder.is_dir():
        parser.error("not a folder")

    files, unreadable = [], 0
    for folder, folders, names in os.walk(args.folder):
        folders[:] = sorted(d for d in folders if not d.startswith("."))
        for name in sorted(names):
            path = Path(folder, name)
            if name.startswith(".") or path.is_symlink() or not path.is_file():
                continue
            try:
                files.append((path, path.stat()))
            except OSError:
                unreadable += 1
    if not files:
        raise SystemExit("No files found.")

    by_type, by_size, issues, examples = defaultdict(list), defaultdict(list), Counter(), {}

    def issue(name, path):
        issues[name] += 1
        examples.setdefault(name, str(path.relative_to(args.folder)))

    for path, stat in files:
        by_type[path.suffix.lower().lstrip(".") or "(none)"].append(stat.st_size)
        by_size[stat.st_size].append(path)
        if not stat.st_size:
            issue("empty file", path)
    copies = 0
    for size, group in by_size.items():
        if size and len(group) > 1:
            seen = set()
            for path in group:
                try:
                    value = digest(path)
                except OSError:
                    continue
                if value in seen:
                    copies += 1
                    issue("exact copy of another file", path)
                seen.add(value)

    usable = [path for path, stat in files if stat.st_size]
    sample = random.Random(args.seed).sample(usable, min(args.sample, len(usable)))
    words, personal, normal, near = [], Counter(), set(), 0
    for path in sample:
        suffix = path.suffix.lower().lstrip(".")
        try:
            with path.open("rb") as handle:
                kind = real_kind(handle.read(16))
            expected = SAME.get(suffix, suffix)
            if kind != expected and (kind or expected in KNOWN):
                issue("content doesn't match the extension", path)
            text, problem = text_of(path, suffix, kind)
        except OSError:
            issue("unreadable", path)
            continue
        if problem:
            issue(problem, path)
        if text is None:
            continue
        tokens = re.findall(r"\w+", text.lower())
        words.append(len(tokens))
        if tokens:
            mark = hash(tuple(tokens))
            near += mark in normal
            normal.add(mark)
        if "\ufffd" in text:
            issue("broken characters", path)
        for name, pattern in PERSONAL.items():
            if any(name != "card number" or luhn(m[0]) for m in pattern.finditer(text)):
                personal[name] += 1

    dates = [datetime.fromtimestamp(stat.st_mtime, timezone.utc).date() for _, stat in files]
    print(
        f"Files: {len(files)}   Total: {sum(s.st_size for _, s in files) / 1e6:.1f} MB   "
        f"Modified: {min(dates)} to {max(dates)}   Exact copies: {copies}"
    )
    if unreadable:
        print(f"Files that couldn't be read: {unreadable}")
    print("\n| Type | Files | Median KB | Largest KB |\n| --- | --- | --- | --- |")
    for name, sizes in sorted(by_type.items(), key=lambda item: -len(item[1])):
        print(f"| {name} | {len(sizes)} | {median(sizes) / 1e3:.1f} | {max(sizes) / 1e3:.1f} |")
    print(f"\nContent checked in {len(sample)} of {len(usable)} non-empty files (seed {args.seed}).")
    if words:
        print(
            f"Text found in {len(words)} files. Words: lowest {min(words)}, median {median(words):.0f}, highest {max(words)}. "
            f"Same text as another file: {near}. PDFs: first 5 pages only."
        )
    print(
        "Files with possible personal data: " + (", ".join(f"{k} {n}" for k, n in personal.items()) or "none detected")
    )
    print("\n| Problem | Files | Example |\n| --- | --- | --- |")
    for name, count in issues.most_common():
        print(f"| {name} | {count} | {examples[name]} |")


if __name__ == "__main__":
    main()
