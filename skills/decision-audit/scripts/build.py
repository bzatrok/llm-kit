#!/usr/bin/env python3
"""Builds DECISIONS.html from DECISIONS.md. Stops, and writes nothing, when the record has a problem.

Usage: python3 build.py [path/to/DECISIONS.md]
"""
import datetime
import json
import pathlib
import re
import sys

FIELDS = ("Area", "When", "Decided by", "Source", "Options", "Picked", "Why", "Replaces", "Commit")
REQUIRED = ("When", "Decided by", "Source", "Picked", "Why")


def parse(text):
    """(entries, problems). Lines before the first entry are free text."""
    entries, problems, key = [], [], None
    for n, line in enumerate(text.splitlines(), 1):
        head = re.match(r"## (D-\d+) · (.+)$", line)
        field = re.match(r"- ([A-Za-z ]+): (.*)$", line)
        if head:
            entries.append({"id": head[1], "title": head[2].strip()})
            key = None
        elif line.startswith("## "):
            problems.append(f"line {n}: heading is not `## D-001 · Title`")
        elif not entries or not line.strip():
            continue
        elif field and field[1] in FIELDS and field[1] not in entries[-1]:
            key = field[1]
            entries[-1][key] = field[2].strip()
        elif key and line.startswith("  "):
            entries[-1][key] += "\n" + line.strip()
        else:
            problems.append(f"line {n}: unknown or repeated line: {line[:60]}")
    return entries, problems


def check(entries):
    problems, by_id = [], {}
    for e in entries:
        if e["id"] in by_id:
            problems.append(f"{e['id']}: the number is used twice")
        problems += [f"{e['id']}: no {k}" for k in REQUIRED if not e.get(k)]
        if e.get("When"):
            try:
                datetime.datetime.fromisoformat(e["When"])
            except ValueError:
                problems.append(f"{e['id']}: When is not `YYYY-MM-DD HH:MM`")
        old = e.get("Replaces")
        if old in by_id and "ReplacedBy" in by_id[old]:
            problems.append(f"{e['id']}: {old} is already replaced by {by_id[old]['ReplacedBy']}")
        elif old in by_id:
            by_id[old]["ReplacedBy"] = e["id"]
        elif old:
            problems.append(f"{e['id']}: replaces {old}, which is not an earlier entry")
        by_id[e["id"]] = e
    return problems


def main():
    source = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "DECISIONS.md")
    entries, problems = parse(source.read_text(encoding="utf-8"))
    problems += check(entries)
    if problems:
        sys.exit("\n".join(problems))
    entries.sort(key=lambda e: e["When"])
    template = pathlib.Path(__file__).resolve().parent.parent / "template.html"
    data = json.dumps(entries, ensure_ascii=False).replace("<", "\\u003c")
    out = source.with_suffix(".html")
    out.write_text(template.read_text(encoding="utf-8").replace("__DATA__", data), encoding="utf-8")
    print(f"{out}: {len(entries)} decisions")


if __name__ == "__main__":
    main()
