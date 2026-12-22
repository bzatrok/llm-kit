#!/usr/bin/env python3
"""Checks every skill in skills/ and its README row. Prints one line per problem; exit 1 when there is one.

Usage: python3 scripts/check-skills.py
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAX_DESC = 520   # characters; all descriptions are loaded in every session
MAX_ROW = 170    # characters of the README text
PRIVATE = re.compile(r"/Users/|bzatrok")
HOME_DIR = re.compile(r"~/(?:prod|dev)/")   # folders of one machine
OUTSIDE = {"anatomy", "dataviz"}   # skills from other places that ours may name
OWN_DIRS = ("references/", "templates/", "example/", "scripts/")
bad = []


def header(name, text):
    """The keys of the frontmatter. Reports values that a strict YAML parser refuses or reads differently."""
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        bad.append(f"{name}: no frontmatter")
        return {}
    out = {}
    for line in m[1].splitlines():
        key, sep, value = line.partition(": ")
        if not sep or not re.fullmatch(r"[a-z-]+", key):
            bad.append(f"{name}: frontmatter line is not `key: value` on one line: {line[:60]}")
            continue
        quoted = len(value) > 1 and value[0] == value[-1] and value[0] in "\"'"
        if not quoted and (": " in value or " #" in value or value[0] in "[{&*!|>%@`\"'"):
            bad.append(f"{name}: {key} needs quotes, or no colon followed by a space: it is not valid YAML")
        out[key] = value[1:-1].replace("''", "'") if quoted else value
    return out


skills = {p.parent.name: p for p in sorted((ROOT / "skills").glob("*/SKILL.md"))}
files = {n: {str(f.relative_to(p.parent)) for f in p.parent.rglob("*") if f.is_file() and "__pycache__" not in f.parts}
         for n, p in skills.items()}
phrases = {}
for d in sorted((ROOT / "skills").iterdir()):
    if d.is_dir() and d.name not in skills:
        bad.append(f"{d.name}: no SKILL.md")

for name, path in skills.items():
    if "SOURCE.md" in files[name]:   # an unchanged copy from another author: its text is not ours to correct
        continue
    text = path.read_text(encoding="utf-8")
    h = header(name, text)
    desc = h.get("description", "")
    if h.get("name") != name:
        bad.append(f"{name}: frontmatter name is {h.get('name')!r}")
    if not desc:
        bad.append(f"{name}: no description")
    if len(desc) > MAX_DESC:
        bad.append(f"{name}: description has {len(desc)} characters, the limit is {MAX_DESC}")
    if h.get("disable-model-invocation") != "true":
        if desc.startswith("Use when"):
            bad.append(f"{name}: description must say what the skill does before \"Use when\"")
        elif "Use when" not in desc:
            bad.append(f"{name}: description has no \"Use when\"")
        for q in re.findall(r'"([^"]+)"', desc):
            phrases.setdefault(q.lower().strip(" ."), []).append(name)
        named = re.findall(r"\buse ([a-z]+(?:-[a-z0-9]+)+)\b", desc) + re.findall(r"\bNot for [^.]*, use ([a-z0-9-]+)", desc)
        for other in sorted(set(named)):
            if other not in skills:
                bad.append(f"{name}: description sends the reader to {other}, which is not in this repo")

    for n, line in enumerate(text.splitlines(), 1):
        for other in re.findall(r"`([a-z][a-z0-9-]+)` skill\b|\b(?:[Ii]nvoke|[Oo]ffer|(?:[Aa]sk|[Ww]rite)[^.`]* with) `([a-z]+-[a-z0-9-]+)`", line):
            other = other[0] or other[1]
            if other not in skills and other not in OUTSIDE:
                bad.append(f"{name}:{n}: names the skill {other}, which is not in this repo")
        if HOME_DIR.search(line):
            bad.append(f"{name}:{n}: path that exists on one machine only")
        refs = re.findall(r"`([\w./-]+\.\w+)`", line) + re.findall(r"\]\((\.\.?/[\w./-]+)\)", line)
        for ref in re.findall(r"\]\(\./([\w./-]+)\)", line):
            if ref not in files[name]:
                bad.append(f"{name}:{n}: the link ./{ref} has no file in the skill folder")
        for ref in refs:
            ref = ref.removeprefix("./")
            if ref in files[name] or "/_Files/" in ref:
                continue
            if ref.startswith("../"):
                if not (path.parent / ref).exists():
                    bad.append(f"{name}:{n}: {ref} does not exist")
            elif ref.startswith(OWN_DIRS):
                owner = [o for o in files if ref in files[o]]
                near = "\n".join(text.splitlines()[max(0, n - 3):n])   # the owner can be named up to two lines earlier
                if not any(o in near for o in owner):
                    bad.append(f"{name}:{n}: {ref} is not in the skill folder")

HEAD = "## Research the input and check the truth\n"
shared = {n: p.read_text(encoding="utf-8").split(HEAD)[1].split("\n## ")[0].strip() for n, p in skills.items()
          if HEAD in p.read_text(encoding="utf-8")}
first = next(iter(shared), None)
for name, part in shared.items():
    if part != shared[first]:
        bad.append(f"{name}: the shared section \"{HEAD[3:-1]}\" differs from the one in {first}")

for q, who in phrases.items():
    if len(set(who)) > 1:
        bad.append(f"trigger \"{q}\" is claimed by {', '.join(sorted(set(who)))}")

for f in sorted(x for d in ("skills", "mods") for x in (ROOT / d).rglob("*")):
    if f.is_file() and f.suffix not in {".png", ".jpg", ".pyc"}:
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if PRIVATE.search(line):
                bad.append(f"{f.relative_to(ROOT)}:{n}: private path or name")

part = (ROOT / "README.md").read_text(encoding="utf-8").split("\n## Skills\n")[1].split("\n## ")[0]
rows = dict(re.findall(r"^\| `([\w-]+)` \| (.+?) \|$", part, re.M))
for name in sorted(set(skills) ^ set(rows)):
    bad.append(f"README: {name} has " + ("no row" if name in skills else "a row but no skill folder"))
for name, row in rows.items():
    if len(row) > MAX_ROW:
        bad.append(f"README: the {name} row has {len(row)} characters, the limit is {MAX_ROW}")

print("\n".join(bad) if bad else f"{len(skills)} skills: no problems")
sys.exit(1 if bad else 0)
