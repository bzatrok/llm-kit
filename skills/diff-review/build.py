#!/usr/bin/env python3
"""Build one diff-review page: a git diff, one row per block, with comments on code lines.

Usage:
  build.py <spec.json> <out.html> [--repo <path>]     build the page
  build.py --init [--repo <path>] [--range <range>]   print a starter spec for the diff
  build.py --init --patch <file.diff>                 the same, from a saved patch
  --no-read <path> (with --init, repeatable)          a file whose content git must not print

The spec names every file of the diff exactly once. The build fails when the rows
and the diff do not match. Block ids are kept in <spec>.ids.json next to the spec,
so an id stays the same when rows are added, moved or reworded.
"""
import argparse
import datetime
import fnmatch
import hashlib
import html
import json
import pathlib
import re
import subprocess
import sys
import urllib.parse

CLIP_OVER = 22  # an open block with more shown lines than this starts folded; the template sets the visible height
TEMPLATE = pathlib.Path(__file__).with_name("template.html")

PALETTE = {
    "red": ("#b4472f", "#e98a72"), "blue": ("#2f6db4", "#7fb0ea"), "teal": ("#2a7d6b", "#63c9b1"),
    "purple": ("#7a5ca8", "#b79be0"), "amber": ("#946312", "#e0b070"), "green": ("#3d7f2f", "#8fd07a"),
    "pink": ("#b03f7a", "#ea8fbf"), "slate": ("#56606e", "#a3adba"),
}
SPEC_KEYS = {"title", "shows", "pr", "terms", "answers", "id", "range", "patch", "repo_name", "branch", "head", "facts",
             "strip_comments", "line_numbers", "areas", "no_read", "rows"}
AREA_KEYS = {"key", "name", "subtitle", "colour", "prefix"}
ROW_KEYS = {"area", "file", "files", "kind", "title", "before", "context", "what", "points", "collapsed", "hide_code", "extra",
            "blocks", "strip_comments", "small"}
BLOCK_KEYS = {"start", "title", "before", "context", "what", "points", "extra", "collapsed", "small"}
RESERVED = {"tip", "general", "count", "toast", "manual", "nostore", "side-hide", "side-open", "theme"}


class Problems(Exception):
    pass


def fail(*lines):
    raise Problems("\n".join(lines))


# ---------------------------------------------------------------- git
class Git:
    def __init__(self, repo):
        self.repo = str(repo)

    def run(self, *args, ok=(0,)):
        p = subprocess.run(["git", "-C", self.repo, "-c", "core.quotepath=off", *args],
                           capture_output=True, text=True, errors="replace")
        if p.returncode not in ok:
            fail(f"git {' '.join(args)} failed: {p.stderr.strip()}")
        return p.stdout

    def has(self, ref):
        p = subprocess.run(["git", "-C", self.repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}"],
                           capture_output=True, text=True)
        return p.returncode == 0

    def main_branch(self):
        p = subprocess.run(["git", "-C", self.repo, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"],
                           capture_output=True, text=True)
        if p.returncode == 0 and p.stdout.strip():
            name = p.stdout.strip().split("/", 1)[-1]
            if self.has(name):
                return name
            return p.stdout.strip()
        for name in ("main", "master", "origin/main", "origin/master"):
            if self.has(name):
                return name
        fail("no range given and no main or master branch found: set \"range\" in the spec")

    def repo_name(self):
        common = pathlib.Path(self.run("rev-parse", "--path-format=absolute", "--git-common-dir").strip())
        if common.name == ".git":
            return common.parent.name
        return pathlib.Path(self.run("rev-parse", "--show-toplevel").strip()).name


def collect_git(git, rng, no_read):
    """Returns (files, facts). The content of a no_read path is never asked from git."""
    worktree = rng == "worktree"
    if rng.startswith("-") or " " in rng:
        fail(f"range: {rng!r} is not a git range")
    target = ["HEAD"] if worktree else [rng]
    spec = [":/"] + [f":(top,exclude,literal){p}" for p in no_read]
    files = parse_patch(git.run("diff", "--no-color", "--no-ext-diff", "-M", "-U3", *target, "--", *spec))
    # numstat gives the complete file list and the line counts, also for the no_read paths
    tokens = git.run("diff", "--numstat", "-z", "-M", *target).split("\0")
    i = 0
    while i < len(tokens) and tokens[i]:
        added, deleted, path = tokens[i].split("\t", 2)
        old = None
        if not path:
            old, path = tokens[i + 1], tokens[i + 2]
            i += 2
        i += 1
        if path not in files:
            files[path] = new_file(path)
            files[path]["old"] = old
            if old:
                files[path]["status"] = "renamed"
        if added == "-":
            files[path]["binary"] = True
        else:
            files[path]["numstat"] = (int(added), int(deleted))
    if worktree:
        for path in git.run("ls-files", "--others", "--exclude-standard", "-z").split("\0"):
            if not path:
                continue
            if path in no_read:
                files[path] = new_file(path)
                files[path]["status"] = "new"
                continue
            out = git.run("diff", "--no-color", "--no-index", "-U3", "--", "/dev/null", path, ok=(0, 1))
            for parsed in parse_patch(out).values():
                parsed["path"], parsed["status"] = path, "new"
                files[path] = parsed
    head = git.run("rev-parse", "--short", "HEAD").strip()
    branch = git.run("rev-parse", "--abbrev-ref", "HEAD").strip()
    facts = {"repo": git.repo_name(), "branch": branch, "head": head, "range": rng, "commits": None}
    if worktree:
        facts["range"] = "uncommitted changes against HEAD"
    else:
        m = re.match(r"^(.+?)\.{2,3}(.*)$", rng)
        if m:
            facts["base"] = m.group(1)
            facts["commits"] = git.run("rev-list", "--count", f"{m.group(1)}..{m.group(2) or 'HEAD'}").strip()
    return files, facts


# ---------------------------------------------------------------- patch parsing
def new_file(path):
    return {"path": path, "old": None, "status": "modified", "binary": False, "lines": [], "numstat": None}


def unquote(path):
    if len(path) > 1 and path[0] == '"' and path[-1] == '"':
        path = path[1:-1].replace('\\"', '"').replace("\\t", "\t").replace("\\\\", "\\")
    return path


def strip_prefix(path):
    path = unquote(path.split("\t")[0])
    if path == "/dev/null":
        return None
    return path[2:] if path[:2] in ("a/", "b/") else path


def parse_patch(text):
    """Unified diff text to {path: file}. A line is (sign, text, new line number); sign is + - space or @."""
    files, cur = {}, None
    old_left = new_left = new_no = 0

    def close():
        if cur is not None:
            files[cur["path"]] = cur

    for raw in text.split("\n"):
        if raw.startswith("diff --git "):
            close()
            rest = raw[len("diff --git "):]
            n = (len(rest) - 5) // 2
            path = rest[2:2 + n] if rest == f"a/{rest[2:2 + n]} b/{rest[2:2 + n]}" else unquote(rest.split(" b/")[-1])
            cur = new_file(path)
            old_left = new_left = 0
            continue
        if cur is None:
            continue
        if old_left > 0 or new_left > 0:
            sign, body = (raw[:1] or " "), raw[1:]
            if sign == "\\":
                continue
            if sign == "+":
                cur["lines"].append(("+", body, new_no))
                new_no += 1
                new_left -= 1
            elif sign == "-":
                cur["lines"].append(("-", body, None))
                old_left -= 1
            else:
                cur["lines"].append((" ", body, new_no))
                new_no += 1
                new_left -= 1
                old_left -= 1
            continue
        m = re.match(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@ ?(.*)$", raw)
        if m:
            old_left = int(m.group(1)) if m.group(1) is not None else 1
            new_left = int(m.group(3)) if m.group(3) is not None else 1
            new_no = int(m.group(2))
            cur["lines"].append(("@", m.group(4).strip(), None))
        elif raw.startswith("new file mode"):
            cur["status"] = "new"
        elif raw.startswith("deleted file mode"):
            cur["status"] = "deleted"
        elif raw.startswith("rename from "):
            cur["old"], cur["status"] = unquote(raw[len("rename from "):]), "renamed"
        elif raw.startswith("rename to "):
            cur["path"] = unquote(raw[len("rename to "):])
        elif raw.startswith("--- "):
            old = strip_prefix(raw[4:])
            if old is None:
                cur["status"] = "new"
        elif raw.startswith("+++ "):
            new = strip_prefix(raw[4:])
            if new is None:
                cur["status"] = "deleted"
            else:
                cur["path"] = new
        elif raw.startswith("Binary files ") or raw.startswith("GIT binary patch"):
            cur["binary"] = True
    close()
    return files


def typed_lines(path, entries):
    """Hand-typed lines of a no_read file. The first character of each entry is the sign."""
    out = []
    for n, entry in enumerate(entries, 1):
        if not isinstance(entry, str) or entry[:1] not in ("+", "-", " ", "@"):
            fail(f"no_read {path}: line {n} must be a string that starts with '+', '-', ' ' or '@'")
        sign, body = entry[0], entry[1:]
        out.append((sign, body.strip() if sign == "@" else body, None))
    return out


# ---------------------------------------------------------------- comments
HASH = {"py", "sh", "yaml", "toml", "rb", "docker", "make", "tf", "conf", "pl", "r"}
SLASH = {"js", "go", "rs", "java", "c", "cs", "swift", "kt", "groovy", "php", "scala"}
DASH = {"lua", "sql", "hs"}
EXT = {"yml": "yaml", "bash": "sh", "zsh": "sh", "ts": "js", "tsx": "js", "jsx": "js", "mjs": "js", "cjs": "js",
       "h": "c", "hpp": "c", "cc": "c", "cpp": "c", "kts": "kt", "gradle": "groovy", "mk": "make", "hcl": "tf",
       "tfvars": "tf", "ini": "conf", "cfg": "conf"}
NAMES = {"Dockerfile": "docker", "Makefile": "make", "Jenkinsfile": "groovy", "Containerfile": "docker"}


def lang_of(path):
    name = path.rsplit("/", 1)[-1]
    for suffix in (".j2", ".tmpl", ".tpl", ".in", ".example"):
        if name.endswith(suffix) and "." in name[:-len(suffix)]:
            name = name[:-len(suffix)]
    if name in NAMES or name.split(".")[0] in NAMES:
        return NAMES.get(name) or NAMES[name.split(".")[0]]
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return EXT.get(ext, ext or "txt")


def collapse_blanks(lines):
    out = []
    for line in lines:
        blank = line[0] != "@" and not line[1].strip()
        if blank and (not out or out[-1][0] == "@" or not out[-1][1].strip()):
            continue
        out.append(line)
    while out and out[-1][0] != "@" and not out[-1][1].strip():
        out.pop()
    return out


def strip_comments(lines, lang):
    """Drops comment-only lines and Python docstrings. Code with a trailing comment stays as it is."""
    out, in_doc = [], False
    for line in lines:
        sign, text = line[0], line[1]
        s = text.strip()
        if sign == "@":
            out.append(line)
            continue
        if lang == "py":
            if s.startswith('"""') or s.startswith("'''"):
                quote = s[:3]
                if not (len(s) > 3 and s.endswith(quote)):
                    in_doc = not in_doc
                continue
            if in_doc:
                if s.endswith('"""') or s.endswith("'''"):
                    in_doc = False
                continue
        if lang in HASH and s.startswith("#") and not s.startswith("#!"):
            continue
        if lang in DASH and (s == "--" or s.startswith("-- ") or s.startswith("---")):
            continue
        if lang in SLASH and s.startswith("//"):
            continue
        out.append(line)
    return out


# ---------------------------------------------------------------- highlighting
KW = {
    "lua": "local function return if then else elseif end for in do while repeat until not and or nil true false",
    "py": "def class return if elif else for in while not and or None True False import from try except finally "
          "with as raise continue break is lambda yield async await pass",
    "sh": "if then else elif fi for in do done while case esac function local exit set trap echo return export",
    "groovy": "def if else return stage steps script pipeline agent parameters environment when sh echo",
    "docker": "FROM AS WORKDIR COPY ADD RUN ENV ARG USER ENTRYPOINT CMD EXPOSE LABEL",
    "yaml": "true false null",
    "js": "const let var function return if else for of in while class extends new import from export default "
          "async await try catch finally throw typeof null undefined true false this interface type",
    "go": "func return if else for range package import type struct interface var const defer go chan map "
          "switch case default nil true false",
    "rs": "fn let mut return if else for in while loop match impl struct enum trait pub use mod crate self "
          "async await true false",
    "sql": "select from where insert into update delete create table alter drop index join on and or not null "
           "SELECT FROM WHERE INSERT INTO UPDATE DELETE CREATE TABLE ALTER DROP INDEX JOIN ON AND OR NOT NULL",
    "c": "if else for while return switch case default break continue struct class public private static const "
         "void int new try catch throw null true false",
}
for _lang in ("java", "cs", "kt", "swift", "php", "scala"):
    KW[_lang] = KW["c"]
STR = r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\''
# A number is highlighted only when it stands alone: not inside 0.0.0.0, 8.10.3, 32mb, v2 or 2024-01-31.
NUM = r"(?<![\w.])(?<!\d-)\d+(?:\.\d+)?(?![\w.])(?!-\d)"
YKEY = re.compile(r"^(\s*(?:- )?)([A-Za-z_][\w.\-/]*)(:)(?=\s|$)(.*)$")
PATTERNS = {}


def pattern(lang):
    if lang not in PATTERNS:
        words = KW.get(lang, "").split()
        kw = r"\b(?:" + "|".join(map(re.escape, words)) + r")\b" if words else r"(?!x)x"
        if lang in HASH:
            comment = r"(?:(?<=\s)|^)#.*$"
        elif lang in SLASH:
            comment = r"//.*$"
        elif lang in DASH:
            comment = r"--.*$"
        else:
            comment = r"(?!x)x"
        PATTERNS[lang] = re.compile(f"({STR})|({comment})|({kw})|({NUM})")
    return PATTERNS[lang]


def hl_code(text, lang):
    out, pos = [], 0
    for m in pattern(lang).finditer(text):
        out.append(html.escape(text[pos:m.start()], quote=False))
        cls = "s" if m.group(1) else "m" if m.group(2) else "k" if m.group(3) else "n"
        out.append(f'<span class="{cls}">{html.escape(m.group(0), quote=False)}</span>')
        pos = m.end()
    out.append(html.escape(text[pos:], quote=False))
    return "".join(out)


def yaml_value(text):
    """An unquoted value gets the string colour too. Block markers, anchors and flow lists stay plain."""
    out = hl_code(text, "yaml")
    value = text.strip()
    if not value or "<span" in out or value[0] in "|>&*{[":
        return out
    at = text.index(value)
    return f'{text[:at]}<span class="s">{html.escape(value, quote=False)}</span>{text[at + len(value):]}'


def hl(text, lang):
    if lang == "yaml":
        m = YKEY.match(text)
        if m:
            return (html.escape(m.group(1), quote=False) + f'<span class="y">{html.escape(m.group(2), quote=False)}</span>:'
                    + yaml_value(m.group(4)))
    return hl_code(text, lang)


def render_code(lines, lang, numbers):
    rows = []
    for sign, text, no in lines:
        gutter = f"<b>{no if no else ''}</b>" if numbers else ""
        if sign == "@":
            rows.append(f'<div class="ln h">{gutter}<i></i><span class="tx">… {html.escape(text, quote=False)}</span></div>')
            continue
        cls = {"+": "a", "-": "d", " ": "c"}[sign]
        at = f' data-n="{no}"' if no else ""
        mark = {"+": "+", "-": "−", " ": ""}[sign]
        rows.append(f'<div class="ln {cls}"{at}>{gutter}<i>{mark}</i><span class="tx">{hl(text, lang) or " "}</span></div>')
    return '<pre class="code">' + "".join(rows) + "</pre>"


def split_blocks(path, lines, starts):
    """Cuts lines at the first line that matches each start pattern. Block 1 always begins at the top."""
    idx = []
    for n, pat in enumerate(starts, 1):
        try:
            rx = re.compile(pat)
        except re.error as e:
            fail(f"{path}: block {n} start {pat!r} is not a valid regex: {e}")
        i = next((k for k, line in enumerate(lines) if line[0] != "@" and rx.search(line[1])), None)
        if i is None:
            fail(f"{path}: block {n} start {pat!r} matches no line of the shown diff")
        if idx and i <= idx[-1]:
            fail(f"{path}: block {n} start {pat!r} matches at or before the start of block {n - 1}; "
                 "put the blocks in file order")
        idx.append(i)
    idx[0] = 0
    idx.append(len(lines))
    return [lines[idx[n]:idx[n + 1]] for n in range(len(starts))]


# ---------------------------------------------------------------- text
def md(text):
    """Spec text: escaped, with `code` and **bold**."""
    out = html.escape(text, quote=False)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", out)


def plain(text):
    return re.sub(r"\*\*([^*]+)\*\*", r"\1", text).replace("`", "")


def points_html(points):
    return "<ul>" + "".join(f"<li>{md(p)}</li>" for p in points) + "</ul>" if points else ""


def load_html(value, base, where):
    """A raw HTML fragment: a string, or {"file": path relative to the spec}."""
    if not value:
        return ""
    if isinstance(value, dict):
        if set(value) != {"file"}:
            fail(f"{where}: use a string of HTML or {{\"file\": \"path\"}}")
        path = base / value["file"]
        if not path.is_file():
            fail(f"{where}: file not found: {path}")
        value = path.read_text(encoding="utf-8")
    if not isinstance(value, str):
        fail(f"{where}: must be a string of HTML or {{\"file\": \"path\"}}")
    if re.search(r"<script|<link\b|<iframe|@import|\bsrc\s*=\s*[\"']?(?:https?:)?//|url\(\s*[\"']?(?:https?:)?//", value, re.I):
        fail(f"{where}: no scripts and no external assets; the page is one self-contained file")
    return value


# ---------------------------------------------------------------- spec
def check_spec(spec):
    p = []

    def text(obj, key, where, need=True):
        v = obj.get(key)
        if v is None and not need:
            return
        if not isinstance(v, str) or not v.strip():
            p.append(f"{where}: {key} is missing or empty")

    def unknown(obj, allowed, where):
        for key in sorted(set(obj) - allowed):
            p.append(f"{where}: unknown key {key!r}")

    if not isinstance(spec, dict):
        fail("spec: must be a JSON object")
    unknown(spec, SPEC_KEYS, "spec")
    for key in ("title", "shows", "answers"):
        text(spec, key, "spec")
    if "pr" in spec and not re.match(r"^https?://[^\s\"'<>]+$", str(spec["pr"])):
        p.append("spec: pr must be the http(s) address of the PR, or be left out")
    areas = spec.get("areas")
    if not isinstance(areas, list) or not areas:
        fail("spec: areas is missing or empty")
    keys, prefixes = set(), set()
    for a in areas:
        where = f"area {a.get('key')!r}"
        unknown(a, AREA_KEYS, where)
        key = a.get("key")
        if not isinstance(key, str) or not re.match(r"^[a-z][a-z0-9-]*$", key) or key in RESERVED or key.startswith("small-"):
            p.append(f"{where}: key must be lowercase letters, digits and '-', and not one of {sorted(RESERVED)} or small-*")
            continue
        if key in keys:
            p.append(f"{where}: duplicate key")
        keys.add(key)
        text(a, "name", where)
        text(a, "subtitle", where)
        a.setdefault("prefix", key[0].upper())
        if not re.match(r"^[A-Z]{1,3}$", str(a["prefix"])):
            p.append(f"{where}: prefix must be 1 to 3 capital letters")
        elif a["prefix"] in prefixes:
            p.append(f"{where}: prefix {a['prefix']!r} is used by another area; set \"prefix\"")
        prefixes.add(a["prefix"])
        c = a.get("colour")
        ok = c in PALETTE or (isinstance(c, dict) and set(c) == {"light", "dark"}
                              and all(re.match(r"^#[0-9a-fA-F]{6}$", str(v)) for v in c.values()))
        if not ok:
            p.append(f"{where}: colour must be one of {sorted(PALETTE)} or {{\"light\": \"#rrggbb\", \"dark\": \"#rrggbb\"}}")
    rows = spec.get("rows")
    if not isinstance(rows, list) or not rows:
        fail(*p, "spec: rows is missing or empty")
    for n, r in enumerate(rows, 1):
        where = f"row {n} ({r.get('file') or r.get('files')})"
        unknown(r, ROW_KEYS, where)
        if r.get("area") not in keys:
            p.append(f"{where}: area {r.get('area')!r} is not in areas")
        if ("file" in r) == ("files" in r):
            p.append(f"{where}: give exactly one of file or files")
        if "files" in r and (not isinstance(r["files"], list) or not r["files"]
                             or not all(isinstance(g, str) for g in r["files"])):
            p.append(f"{where}: files must be a list of glob patterns")
        if "files" in r and r.get("blocks"):
            p.append(f"{where}: a files row cannot have blocks")
        text(r, "kind", where)
        if not isinstance(r.get("small", False), bool):
            p.append(f"{where}: small must be true or false")
        if r.get("small") and r.get("blocks"):
            p.append(f"{where}: put small on the blocks, not on a row that has blocks")
        if not isinstance(r.get("points", []), list):
            p.append(f"{where}: points must be a list")
        blocks = r.get("blocks")
        if blocks:
            if not isinstance(blocks, list):
                p.append(f"{where}: blocks must be a list")
                continue
            starts = set()
            for bn, b in enumerate(blocks, 1):
                bw = f"{where} block {bn}"
                unknown(b, BLOCK_KEYS, bw)
                for key in ("start", "title", "what"):
                    text(b, key, bw)
                if b.get("start") in starts:
                    p.append(f"{bw}: start is the same as another block of this file")
                starts.add(b.get("start"))
                if not isinstance(b.get("small", False), bool):
                    p.append(f"{bw}: small must be true or false")
                if not isinstance(b.get("points", []), list):
                    p.append(f"{bw}: points must be a list")
        else:
            text(r, "title", where)
            text(r, "what", where)
    if not isinstance(spec.get("terms", []), list) or not all(
            isinstance(t, dict) and set(t) == {"term", "means"} and all(isinstance(v, str) and v.strip() for v in t.values())
            for t in spec.get("terms", [])):
        p.append('terms: must be a list of {"term": "...", "means": "..."}')
    for r in rows:
        for b in r.get("blocks") if isinstance(r.get("blocks"), list) else [r]:
            for key in ("before", "context"):
                if not isinstance(b.get(key, ""), str):
                    p.append(f"{r.get('file') or r.get('files')}: {key} must be text")
    if not isinstance(spec.get("no_read", {}), dict):
        p.append("no_read: must be an object of path to hand-typed lines")
    if p:
        fail(*p)


def assign_ids(spec, lock_path):
    """Gives every row and block an id. Ids already in the lock file stay; new ones get the next free number."""
    lock = {"rows": {}, "blocks": {}}
    if lock_path.is_file():
        try:
            lock.update(json.loads(lock_path.read_text(encoding="utf-8")))
        except ValueError as e:
            fail(f"{lock_path}: not valid JSON ({e}). Fix it or delete it; deleting it renumbers the page.")
    prefix = {a["key"]: a["prefix"] for a in spec["areas"]}
    used = {}
    for rid in lock["rows"].values():
        pre, num = rid.rsplit("-", 1)
        used[pre] = max(used.get(pre, 0), int(num))
    for a in spec["areas"]:
        for r in spec["rows"]:
            if r["area"] != a["key"]:
                continue
            key = r["file"] if "file" in r else "files:" + r["files"][0]
            rid = lock["rows"].get(key)
            if not rid or rid.rsplit("-", 1)[0] != prefix[r["area"]]:
                used[prefix[r["area"]]] = used.get(prefix[r["area"]], 0) + 1
                rid = f"{prefix[r['area']]}-{used[prefix[r['area']]]:02d}"
                lock["rows"][key] = rid
            r["_id"] = rid
            if r.get("blocks"):
                nums = lock["blocks"].setdefault(key, {})
                for b in r["blocks"]:
                    if b["start"] not in nums:
                        nums[b["start"]] = max(nums.values(), default=0) + 1
                    b["_id"] = f"{rid}.{nums[b['start']]}"
    return lock


# ---------------------------------------------------------------- build
def stat_text(f, lines):
    if f["binary"]:
        return "binary"
    added, deleted = f["numstat"] or (sum(1 for l in lines if l[0] == "+"), sum(1 for l in lines if l[0] == "-"))
    parts = [f"+{added}" + (f" −{deleted}" if deleted else "")]
    parts.append({"new": "new file", "deleted": "deleted file", "modified": "existing file",
                  "renamed": f"renamed from {f['old']}"}[f["status"]])
    return " · ".join(parts)


def change_text(f):
    """What the reader must know about the file itself. New and modified files need no word."""
    return {"deleted": "deleted file", "renamed": f"renamed from {f['old']}"}.get(f["status"], "")


def counts(f):
    if f["numstat"]:
        return f["numstat"]
    return sum(1 for l in f["lines"] if l[0] == "+"), sum(1 for l in f["lines"] if l[0] == "-")


def extra_html(extra):
    """The extra panel starts closed. Its first <h4> is the line that opens it."""
    if not extra:
        return ""
    m = re.match(r"\s*<h4[^>]*>(.*?)</h4>", extra, re.S)
    title, rest = (m.group(1), extra[m.end():]) if m else ("More about this block", extra)
    return f'<details class="extra"><summary>{title}</summary><div>{rest}</div></details>'


def clip(code, shown):
    """Folds long code of an open block. The page unfolds it on request or when a comment is in it."""
    if shown <= CLIP_OVER:
        return code
    return f'<div class="clip">{code}<button type="button" class="more-code">Show all {shown} lines</button></div>'


def term_marker(terms):
    """Marks the first use of each term in one block. The page shows its meaning on hover, focus or tap."""
    means = {}
    for t in terms or []:
        for word in t["term"].split("/"):
            means[plain(word).strip().lower()] = plain(t["means"])
    if not means:
        return lambda out: out
    words = "|".join(re.escape(w) for w in sorted(means, key=len, reverse=True))
    rx = re.compile(rf"<code>.*?</code>|<[^>]+>|(?<![\w-])({words})(s?)(?![\w-])", re.I)

    def mark(out):
        seen = set()

        def one(m):
            word = (m.group(1) or "").lower()
            if not word or word in seen:
                return m.group(0)
            seen.add(word)
            return (f'<span class="term" tabindex="0" aria-describedby="tip" data-means="{html.escape(means[word])}">'
                    f"{m.group(0)}</span>")
        return rx.sub(one, out)
    return mark


def say_html(before, context, what, points):
    if not context and not before:
        return f"<p>{md(what)}</p>{points_html(points)}"
    notes = f"<h4>Good to know</h4>{points_html(points)}" if points else ""
    now = f"<h4>Up to now</h4><p>{md(before)}</p>" if before else ""
    why = f"<h4>{'Why change it' if before else 'Why'}</h4><p>{md(context)}</p>" if context else ""
    return f"{now}{why}<h4>{'What changes' if before else 'What this does'}</h4><p>{md(what)}</p>{notes}"


def pr_name(url):
    """The number is the last part of the address that is only digits."""
    n = re.findall(r"/(\d+)(?=/|$)", url)
    return f"PR {n[-1]}" if n else "the PR"


def pr_file(url, path):
    """The address of one file in the PR, for the hosts that have one. None for another host."""
    url = url.rstrip("/")
    if re.search(r"/projects/[^/]+/repos/[^/]+/pull-requests/\d+$", url):   # Bitbucket Data Center
        return f"{url}/diff#{urllib.parse.quote(path)}"
    if re.search(r"/pull/\d+$", url):                                      # GitHub
        return f"{url}/files#diff-{hashlib.sha256(path.encode()).hexdigest()}"
    if re.search(r"/-/merge_requests/\d+$", url):                          # GitLab
        return f"{url}/diffs#{hashlib.sha1(path.encode()).hexdigest()}"
    return None


def path_link(path, pr):
    to = pr and pr_file(pr, path)
    if not to:
        return path_html(path)
    return (f'<a href="{html.escape(to)}" target="_blank" rel="noopener" title="Open this file in {pr_name(pr)}">'
            f'{path_html(path)}</a>')


def path_html(path):
    """The full path. It can break after a slash, and the file name stands out."""
    folder, slash, name = path.rpartition("/")
    folder = html.escape(folder + slash).replace("/", "/<wbr>")
    return f"{folder}<strong>{html.escape(name)}</strong>"


def block_html(mark, area, bid, kind, title, before, context, what, points, stat, path, name, body, extra, has_code, small, size, change):
    esc = html.escape
    tip = esc(f"{path} · {kind} · {stat}")
    head = "" if small else f'<h3><a class="bid" href="#{bid}" title="Link to this block">{bid}</a> {md(title)}</h3>'
    note = f' <b>{esc(change)}</b>' if change else ""
    stale = ("The code in this block changed after you wrote this feedback." if has_code
             else "This block changed after you wrote this feedback.")
    colour = f'data-area="{area["key"]}" style="--ac:var(--a-{area["key"]})"'
    row = f"""<article class="row" {'' if small else f'id="{bid}" '}data-id="{bid}" {colour}>
<div class="say">{head}<p class="path" title="{tip}"><span>{name}{note}</span></p>{mark(say_html(before, context, what, points))}<button type="button" class="cm">Comment on this part</button></div>
<div class="diff">{body}</div>{extra_html(extra)}
<div class="fb" hidden><label for="fb-{bid}">Comment on {bid}</label>
<textarea id="fb-{bid}" data-block="{bid}" rows="1" placeholder="What must change in this block, or what is not clear?"></textarea>
<button type="button" class="one quiet" data-block="{bid}" title="Copy the feedback on {bid} only">Copy {bid}</button>
<p class="stale" hidden>{stale}</p></div>
</article>"""
    if not small:
        return row
    return (f'<details class="sm" id="{bid}" {colour}><summary><span class="bid">{bid}</span><b>{md(title)}</b>'
            f'<span class="gist">{md(what)}</span><em data-cc="{bid}"></em><i>{esc(size)}</i></summary>{row}</details>')


def digest(lines, salt=""):
    data = salt + "\n".join(l[0] + l[1] for l in lines)
    return hashlib.sha1(data.encode("utf-8", "replace")).hexdigest()[:10]


def build(spec_path, out_path, repo):
    spec_path = pathlib.Path(spec_path).resolve()
    base = spec_path.parent
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
    except ValueError as e:
        fail(f"{spec_path}: not valid JSON: {e}")
    check_spec(spec)
    no_read = spec.get("no_read", {})
    typed = {path: typed_lines(path, entries) for path, entries in no_read.items()}

    if spec.get("patch"):
        patch = base / spec["patch"]
        if not patch.is_file():
            fail(f"patch: file not found: {patch}")
        files = parse_patch(patch.read_text(encoding="utf-8", errors="replace"))
        for path in typed:
            if path in files and files[path]["lines"]:
                fail(f"no_read {path}: the patch holds the content of this file. Make the patch again without it "
                     f"(git diff <range> -- . ':(exclude){path}').")
            files.setdefault(path, new_file(path))
        facts = {"repo": spec.get("repo_name", ""), "branch": spec.get("branch", ""), "head": spec.get("head", ""),
                 "range": spec.get("range", ""), "commits": None}
    else:
        git = Git(repo)
        rng = spec.get("range") or git.main_branch() + "...HEAD"
        files, facts = collect_git(git, rng, typed)
        if spec.get("repo_name"):
            facts["repo"] = spec["repo_name"]
    for path, lines in typed.items():
        if path not in files:
            fail(f"no_read {path}: this file is not in the diff")
        files[path]["lines"] = lines
    if not files:
        fail("the diff is empty: check the range")

    # completeness: every file of the diff in exactly one row
    owner, problems = {}, []
    for r in spec["rows"]:
        if "file" in r:
            if r["file"] in owner:
                problems.append(f"{r['file']}: in more than one row")
            owner[r["file"]] = r
    for r in spec["rows"]:
        if "files" in r:
            r["_files"] = [p for p in files if p not in owner and any(fnmatch.fnmatchcase(p, g) for g in r["files"])]
            if not r["_files"]:
                problems.append(f"files {r['files']}: matches no file of the diff that is not already in a row")
            for path in r["_files"]:
                owner[path] = r
    missing = sorted(set(files) - set(owner))
    extra_rows = sorted(p for p, r in owner.items() if p not in files)
    if missing:
        problems.append("in the diff but in no row:\n  " + "\n  ".join(missing))
    if extra_rows:
        problems.append("in a row but not in the diff:\n  " + "\n  ".join(extra_rows))
    if problems:
        fail("rows do not match the diff", *problems)

    lock_path = spec_path.with_name(spec_path.stem + ".ids.json")
    lock = assign_ids(spec, lock_path)
    strip_all = spec.get("strip_comments", True)
    numbers = spec.get("line_numbers", True)
    areas = {a["key"]: a for a in spec["areas"]}
    sections = {k: [] for k in areas}
    smalls = {k: [] for k in areas}
    links = {k: [] for k in areas}
    meta_blocks = []
    bare, old = [], []
    mark = term_marker(spec.get("terms"))

    def add(area, bid, kind, title, before, context, what, points, stat, path, body, extra, lines, has_code=True, small=False,
            name=None, size="", change=""):
        out = block_html(mark, area, bid, kind, title, before, context, what, points, stat, path, name or path_link(path, spec.get("pr")), body, extra,
                         has_code, small, size, change)
        (smalls if small else sections)[area["key"]].append(out)
        if not small and not context:
            bare.append(bid)
        if not before and has_code and files.get(path, {}).get("status") == "modified":
            old.append(bid)
        if not small:
            links[area["key"]].append(f'<a href="#{bid}" title="{bid}"><span>{html.escape(plain(title))}</span>'
                                      f'<em data-cc="{bid}"></em></a>')
        meta_blocks.append({"id": bid, "file": path, "title": plain(title),
                            "hash": digest(lines, body if not has_code else "")})

    for a in spec["areas"]:
        for n, r in enumerate(spec["rows"], 1):
            if r["area"] != a["key"]:
                continue
            where = f"row {n} ({r.get('file') or r.get('files')})"
            extra = load_html(r.get("extra"), base, f"{where}: extra")
            if "files" in r:
                group = r["_files"]
                added = sum(counts(files[p])[0] for p in group)
                deleted = sum(counts(files[p])[1] for p in group)
                items = "".join(f"<li>{html.escape(p)} <b>{html.escape(stat_text(files[p], files[p]['lines']))}</b></li>"
                                for p in group)
                body = f'<details><summary>Show the {len(group)} files</summary><ul class="flist">{items}</ul></details>'
                stat = f"{len(group)} files · +{added}" + (f" −{deleted}" if deleted else "")
                add(a, r["_id"], r["kind"], r["title"], r.get("before", ""), r.get("context", ""), r["what"], r.get("points", []), stat, ", ".join(r["files"]),
                    body, extra, [], has_code=False, small=r.get("small", False), name=html.escape(", ".join(r["files"])),
                    size=f"+{added}" + (f" −{deleted}" if deleted else ""))
                continue
            path = r["file"]
            f = files[path]
            lang = lang_of(path)
            lines = f["lines"]
            if f["status"] == "new":
                lines = [l for l in lines if l[0] != "@"]
            if r.get("strip_comments", strip_all):
                lines = strip_comments(lines, lang)
            lines = collapse_blanks(lines)
            if r.get("blocks"):
                if r.get("hide_code") or f["binary"]:
                    fail(f"{where}: a row with blocks needs its code shown")
                parts = split_blocks(path, lines, [b["start"] for b in r["blocks"]])
                for k, (part, b) in enumerate(zip(parts, r["blocks"]), 1):
                    part = collapse_blanks(part)
                    shown = sum(1 for l in part if l[0] != "@")
                    code = render_code(part, lang, numbers)
                    body = f"<details><summary>Show {shown} lines</summary>{code}</details>" if b.get("collapsed") and not b.get("small") else code if b.get("small") else clip(code, shown)
                    pa, pd = sum(1 for l in part if l[0] == "+"), sum(1 for l in part if l[0] == "-")
                    stat = f"block {k} of {len(parts)} · +{pa}" + (f" −{pd}" if pd else "") + " shown"
                    add(a, b["_id"], r["kind"], b['title'], b.get("before", ""), b.get("context", ""), b["what"], b.get("points", []), stat, path, body,
                        load_html(b.get("extra"), base, f"{where} block {k}: extra"), part,
                        small=b.get("small", False), size=f"+{pa}" + (f" −{pd}" if pd else ""), change=change_text(f))
                if extra:
                    fail(f"{where}: put extra on a block, not on a row that has blocks")
                continue
            shown = sum(1 for l in lines if l[0] != "@")
            has_code = True
            if r.get("hide_code"):
                reason = r["hide_code"] if isinstance(r["hide_code"], str) else "The content of this file is not shown."
                body, has_code = f'<div class="nocode">{md(reason)}</div>', False
            elif f["binary"]:
                body, has_code = '<div class="nocode">Binary file. The content is not shown.</div>', False
            elif not lines:
                body, has_code = '<div class="nocode">No lines to show: only the name or the mode of this file changed, or only comments.</div>', False
            elif r.get("collapsed") and not r.get("small"):
                body = f"<details><summary>Show {shown} lines</summary>{render_code(lines, lang, numbers)}</details>"
            else:
                body = render_code(lines, lang, numbers)
                body = body if r.get("small") else clip(body, shown)
            add(a, r["_id"], r["kind"], r["title"], r.get("before", ""), r.get("context", ""), r["what"], r.get("points", []), stat_text(f, lines), path, body, extra,
                lines if has_code else f["lines"], has_code or bool(f["lines"]),
                small=r.get("small", False), size=stat_text(f, lines).split(" · ")[0], change=change_text(f))

    ids = [b["id"] for b in meta_blocks]
    if len(set(ids)) != len(ids):
        fail("duplicate block ids: delete " + str(lock_path) + " and build again")

    total_a = sum(counts(f)[0] for f in files.values())
    total_d = sum(counts(f)[1] for f in files.values())
    body = []
    for a in spec["areas"]:
        mine = [p for p, r in owner.items() if r["area"] == a["key"]]
        if not sections[a["key"]] and not smalls[a["key"]]:
            fail(f"area {a['key']!r}: no rows. Remove the area or give it rows.")
        adds = sum(counts(files[p])[0] for p in mine)
        few = smalls[a["key"]]
        if few:
            label = f"{len(few)} small {'part' if len(few) == 1 else 'parts'}"
            sections[a["key"]].append(f'<div class="small" id="small-{a["key"]}"><h4>{label} </h4>'
                                      f'{"".join(few)}</div>')
            links[a["key"]].append(f'<a class="more" href="#small-{a["key"]}">+ {label}</a>')
        body.append(f'<section id="{a["key"]}" style="--ac:var(--a-{a["key"]})"><header class="sec"><h2>{md(a["name"])}</h2>'
                    f'<p title="{len(mine)} {"file" if len(mine) == 1 else "files"} · +{adds}">{md(a["subtitle"])}</p></header>'
                    f'{"".join(sections[a["key"]])}</section>')

    nav = []
    for a in spec["areas"]:
        nav.append(f'<div class="grp" style="--ac:var(--a-{a["key"]})"><a class="top" href="#{a["key"]}">{html.escape(a["name"])}</a>'
                   f'<div class="blocks">{"".join(links[a["key"]])}</div></div>')
    nav.append('<a class="top" href="#general">General feedback</a>')

    light = "".join(f"--a-{a['key']}:{(PALETTE.get(a['colour']) if isinstance(a['colour'], str) else (a['colour']['light'], a['colour']['dark']))[0]};"
                    for a in spec["areas"])
    dark = "".join(f"--a-{a['key']}:{(PALETTE.get(a['colour']) if isinstance(a['colour'], str) else (a['colour']['light'], a['colour']['dark']))[1]};"
                   for a in spec["areas"])
    area_css = f":root{{{light}}}\n:root[data-theme=dark]{{{dark}}}"

    line = []
    if facts.get("branch"):
        line.append(f"<code>{html.escape(facts['branch'])}</code>"
                    + (f" at <code>{html.escape(facts['head'])}</code>" if facts.get("head") else ""))
    elif facts.get("range"):
        line.append(html.escape(facts["range"]))
    line.append(f"{len(files)} {'file' if len(files) == 1 else 'files'}, +{total_a} −{total_d}")
    if typed:
        line.append(f"{len(typed)} {'file' if len(typed) == 1 else 'files'} not read, typed in by hand")
    if strip_all:
        line.append("comment lines left out")
    line += [md(x) for x in spec.get("facts", [])]
    tip = f"Range {facts['range']}" if facts.get("range") else ""
    if facts.get("commits"):
        tip += f", {facts['commits']} {'commit' if facts['commits'] == '1' else 'commits'}"

    if old:
        print("warning: blocks of an existing file with no \"before\" (what it does up to now): " + ", ".join(old), file=sys.stderr)
    if bare:
        print("warning: open blocks with no context: " + ", ".join(bare), file=sys.stderr)
    page_id = spec.get("id") or "/".join(x for x in (facts.get("repo"), facts.get("branch"), spec_path.parent.name) if x)
    meta = {"pageId": page_id, "title": plain(spec["title"]), "repo": facts.get("repo", ""), "branch": facts.get("branch", ""),
            "head": facts.get("head", ""), "range": facts.get("range", ""), "pr": spec.get("pr", ""), "spec": str(spec_path),
            "built": datetime.date.today().isoformat(), "blocks": meta_blocks}
    pr = (f' <a class="pr" href="{html.escape(spec["pr"])}" target="_blank" rel="noopener">Open {pr_name(spec["pr"])}</a>'
          if spec.get("pr") else "")
    lead = f'<p class="lead">{md(spec["shows"])}{pr}</p>'
    about = (f'<details class="about"><summary>About this page</summary><p><b>Questions it answers:</b> {md(spec["answers"])}</p>'
            f'<p>{" · ".join(line)}</p>{f"<p>{html.escape(tip)}</p>" if tip else ""}</details>')
    page = TEMPLATE.read_text(encoding="utf-8")
    for token, value in (
        ("<!--@TITLE-->", html.escape(plain(spec["title"]))), ("<!--@H1-->", md(spec["title"])), ("<!--@LEAD-->", lead),
        ("<!--@NAV-->", "".join(nav)),
        ("<!--@ABOUT-->", about), ("<!--@SECTIONS-->", "\n".join(body)), ("/*@AREA_CSS*/", area_css),
        ("/*@META*/{}", json.dumps(meta, ensure_ascii=False).replace("</", "<\\/")),
    ):
        if token not in page:
            fail(f"template.html: token {token} not found")
        page = page.replace(token, value, 1)
    pathlib.Path(out_path).write_text(page, encoding="utf-8")
    lock_path.write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out_path}: {len(page) // 1024} KB, {len(files)} files, {len(ids)} blocks, +{total_a} -{total_d}")
    print(f"ids {ids[0]} to {ids[-1]} are kept in {lock_path}")


def init(repo, rng, patch, no_read):
    """Prints a starter spec: one row per file, in diff order, with the text fields empty."""
    if patch:
        files = parse_patch(pathlib.Path(patch).read_text(encoding="utf-8", errors="replace"))
        source = {"patch": pathlib.Path(patch).name}
    else:
        git = Git(repo)
        rng = rng or git.main_branch() + "...HEAD"
        files, _ = collect_git(git, rng, {p: [] for p in no_read})
        source = {"range": rng}
    spec = {"title": "", "shows": "", "answers": "",
            "terms": [{"term": "", "means": ""}], **source,
            "areas": [{"key": "todo", "name": "", "subtitle": "", "colour": "blue"}],
            "no_read": {p: [] for p in no_read},
            "rows": [{"area": "todo", "file": p, "kind": lang_of(p), "title": "", "context": "", "what": "", "points": []} for p in files]}
    print(json.dumps(spec, indent=2, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--range", dest="rng")
    ap.add_argument("--patch")
    ap.add_argument("--no-read", action="append", default=[], metavar="PATH")
    args = ap.parse_args()
    try:
        if args.init:
            init(args.repo, args.rng, args.patch, args.no_read)
        elif args.spec and args.out:
            build(args.spec, args.out, args.repo)
        else:
            sys.exit(__doc__)
    except Problems as e:
        sys.exit(f"diff-review: build failed\n{e}")


if __name__ == "__main__":
    main()
