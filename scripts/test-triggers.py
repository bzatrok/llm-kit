#!/usr/bin/env python3
"""Sends each request in trigger-tests.json to Claude and checks which skill it starts first.

Usage: python3 scripts/test-triggers.py [--ref GIT_REF] [--runs N] [--model NAME] [--jobs N] [--only N] [--json FILE]

--ref tests the descriptions of an older commit. The skills are stubs: they have the real header and no
instructions, so a run costs one short reply. Your own settings, hooks, skills and MCP servers are not loaded.
This uses your Claude account.
"""
import argparse
import collections
import concurrent.futures as cf
import json
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
a = argparse.ArgumentParser()
a.add_argument("--ref")
a.add_argument("--runs", type=int, default=1)
a.add_argument("--model", default="opus")
a.add_argument("--jobs", type=int, default=6)
a.add_argument("--only", type=int, help="run only the first N requests")
a.add_argument("--json")
a = a.parse_args()


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def headers():
    if a.ref:
        for p in git("ls-tree", "-r", "--name-only", a.ref, "skills/").splitlines():
            if p.count("/") == 2 and p.endswith("/SKILL.md"):
                yield p.split("/")[1], git("show", f"{a.ref}:{p}")
    else:
        for p in sorted((ROOT / "skills").glob("*/SKILL.md")):
            yield p.parent.name, p.read_text(encoding="utf-8")


def ask(work, text):
    """(first skill or "none", cost). An error is reported as "error: ..."."""
    cmd = ["claude", "-p", "--model", a.model, "--setting-sources", "project", "--strict-mcp-config", "--tools", "Skill",
           "--allowedTools", "Skill", "--max-turns", "1", "--no-session-persistence", "--output-format", "stream-json", "--verbose"]
    try:
        r = subprocess.run(cmd, input=text, cwd=work, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return "error: timeout", 0
    skill, cost, seen = "none", 0, False
    for line in r.stdout.splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("type") == "assistant":
            for b in m["message"]["content"]:
                if b.get("type") == "tool_use" and b["name"] == "Skill" and skill == "none":
                    skill = b["input"].get("skill", "?")
        if m.get("type") == "result":
            seen, cost = True, m.get("total_cost_usd", 0)
            if m.get("is_error") and m.get("subtype") != "error_max_turns":
                return f"error: {str(m.get('result') or m.get('subtype'))[:80]}", cost
    return (skill, cost) if seen else (f"error: {(r.stderr or r.stdout)[-80:]}", cost)


tests = json.loads((ROOT / "scripts/trigger-tests.json").read_text(encoding="utf-8"))[:a.only]
with tempfile.TemporaryDirectory() as work:
    for name, text in headers():
        d = pathlib.Path(work, ".claude/skills", name)
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("---\n" + text.split("---\n")[1] + "---\n\nThis is a stub. Reply with OK.\n", encoding="utf-8")
    with cf.ThreadPoolExecutor(a.jobs) as pool:
        got = list(pool.map(lambda t: ask(work, t["ask"]), [t for t in tests for _ in range(a.runs)]))

ok = errors = 0
out = []
for i, t in enumerate(tests):
    picks = [p for p, _ in got[i * a.runs:(i + 1) * a.runs]]
    good = sum(p in t["accept"] for p in picks)
    errors += sum(p.startswith("error") for p in picks)
    ok += good
    out.append({"ask": t["ask"], "accept": t["accept"], "picks": picks})
    counts = ", ".join(f"{p} x{n}" if n > 1 else p for p, n in collections.Counter(picks).items())
    print(f"{'ok  ' if good == a.runs else 'MISS'} {t['ask'].splitlines()[0][:70]:70}  {counts}"
          + ("" if good == a.runs else f"  (expected {' or '.join(t['accept'])})"))
print(f"\n{ok} of {len(got)} right, {errors} errors, ${sum(c for _, c in got):.2f}, model {a.model}, {a.ref or 'working tree'}")
if a.json:
    pathlib.Path(a.json).write_text(json.dumps(out, indent=1), encoding="utf-8")
raise SystemExit(errors > 0)
