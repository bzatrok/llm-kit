#!/usr/bin/env python3
"""Build one HTML page from steps.json and what capture.py recorded.

Usage: build.py <steps.json> <out.html>

Writes nothing when a capture is missing, failed or older than its step.
"""
import base64
import html
import json
import pathlib
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import spec as S  # noqa: E402

MAX_LINES = 7


def rich(text):
    """Escapes, then turns `code` and **bold** into tags."""
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(text))
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)


def command(text):
    e = html.escape(text)
    return f'<div class="cmd"><pre>{e}</pre><button type="button" class="cp" data-copy="{html.escape(text, quote=True)}">Copy</button></div>'


def excerpt(text, match):
    """The lines around the one that passed the check, with that line marked. Returns (html, was it cut)."""
    lines = text.strip("\n").split("\n")
    m = re.search(match, text.strip("\n")) if match else None
    hit = text.strip("\n")[:m.end()].count("\n") if m else None
    at = len(lines) - 1 if hit is None else hit
    first = max(0, min(at - MAX_LINES // 2, len(lines) - MAX_LINES))
    shown = lines[first:first + MAX_LINES]
    body = "\n".join(f"<mark>{html.escape(x)}</mark>" if first + i == hit else html.escape(x) for i, x in enumerate(shown))
    return f'<pre class="out term">{body}</pre>', len(shown) < len(lines)


def finding(f):
    def badge(label, value, tone=""):
        return f'<li class="{tone}"><span>{label}</span>{html.escape(value)}</li>'

    sev = f["severity"]
    rated = f'<span class="rated">Rated by {html.escape(f["rated_by"])}</span>' if f.get("rated_by") else ""
    badges = [badge("Software", f["software"]), badge("Affected", f["affected"], "bad"), badge("Tested", f["tested"])]
    badges.append(badge("Fixed in", f["fixed"], "good") if f.get("fixed") else badge("Fixed in", "no fixed version", "bad"))
    badges += [badge(*x.split("-", 1)) if re.match(r"(CVE|CWE)-", x) else badge("ID", x) for x in f.get("ids", [])]
    parts = [("Impact", f'<p>{rich(f["impact"])}</p>')]
    if f.get("conditions"):
        parts.append(("Conditions", "<ul>" + "".join(f"<li>{rich(x)}</li>" for x in f["conditions"]) + "</ul>"))
    parts += [("Fix", f'<p>{rich(f["fix"])}</p>'), ("Scope", f'<p>{rich(f["scope"])}</p>')]
    if f.get("refs"):
        links = (html.escape(u, quote=True) for u in f["refs"])
        parts.append(("References", "".join(f'<p><a href="{u}" target="_blank" rel="noopener noreferrer">{u}</a></p>' for u in links)))
    rows = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in parts)
    return (f'<div class="box finding"><div class="fh"><h2>Finding</h2><b class="sev {sev.lower()}">{sev} severity</b>{rated}</div>'
            f'<ul class="badges">{"".join(badges)}</ul><dl>{rows}</dl></div>')


def build(spec_path, out):
    spec = S.load(spec_path)
    base = pathlib.Path(spec_path).resolve().parent
    cap_file = base / "captured.json"
    if not cap_file.exists():
        raise S.Problems("captured.json is missing: run capture.py first")
    cap = json.loads(cap_file.read_text(encoding="utf-8"))
    bad = [f"the last capture failed: {cap['error']}"] if cap["error"] else []
    recs = {r["n"]: r for r in cap["steps"]}
    rows, meta, manual, given = [], [], 0, 0
    for n, s in enumerate(spec["steps"], 1):
        r = recs.get(n)
        if not r:
            bad.append(f"step {n}: not captured")
            continue
        if r["fingerprint"] != S.fingerprint(spec, n):
            bad.append(f"step {n}: this step or an earlier one changed after the capture: run capture.py again")
            continue
        if r.get("waiting"):
            bad.append(f"step {n}: waiting for supplied/{r['waiting']} from the user")
            continue
        sid, a = f"S-{n:02}", s.get("action", {})
        meta.append({"id": sid, "title": s["title"]})
        marks = r.get("markers", [])
        picks = [bool(m.get("pick")) for m in s.get("markers", [])]
        tone = [(" class=\"pick\"" if p else " class=\"other\"") if any(picks) else "" for p in picks]
        say = [f'<div class="hd"><b class="no">{n}</b><h2>{html.escape(s["title"])}</h2></div>', f'<p class="do">{rich(s["do"])}</p>']
        if a.get("cmd"):
            say.append(command(a["cmd"]))
        if marks:
            say.append('<ol class="marks">' + "".join(f"<li{tone[i - 1]}><i>{i}</i><span>{rich(m['label'])}</span></li>" for i, m in enumerate(marks, 1)) + "</ol>")
        verdict = '<span class="ran">passed</span>'
        if s.get("manual"):
            verdict = '<span class="notrun">not verified</span>'
        elif r.get("supplied"):
            given += 1
            verdict = '<span class="given">seen in a supplied screenshot</span>'
        say.append(f'<p class="check"><b>Check</b> {rich(s["check"]["text"])} {verdict}</p>')
        more = f'<p><b>If the check fails.</b> {rich(s["ifnot"])}</p>'
        if s.get("why"):
            more += f'<p>{rich(s["why"])}</p>'
        see = f'<p class="cap">{rich(s["see"])}</p>' if s.get("see") else ""
        if s.get("manual"):
            manual += 1
            see += f'<p class="gap"><b>Nobody did this step for this guide.</b> {rich(s["manual"])}</p>'
        elif r.get("shot"):
            png = base / "shots" / r["shot"]
            if not png.is_file() or png.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
                bad.append(f"step {n}: shots/{r['shot']} is missing or is not a PNG")
                continue
            pins = ""
            for i, m in enumerate(marks, 1):
                if not (0 <= m["left"] <= 1 and 0 <= m["y"] <= 1):
                    bad.append(f"step {n}: marker {i} ({m['label']}) is outside the screenshot")
                if m.get("box"):
                    x, y, bw, bh = (f"{v * 100:.2f}%" for v in m["box"])
                    pins += f'<b{tone[i - 1]} style="left:{x};top:{y};width:{bw};height:{bh}"></b>'
                pins += f'<i{tone[i - 1]} style="left:{m["left"] * 100:.2f}%;top:{m["y"] * 100:.2f}%">{i}</i>'
            data = base64.b64encode(png.read_bytes()).decode()
            see += (f'<button type="button" class="shot" aria-label="Enlarge the screenshot of step {n}"><span><img alt="Screenshot of step {n}: '
                    f'{html.escape(s["title"], quote=True)}" src="data:image/png;base64,{data}">{pins}</span></button>')
        else:
            out_text = r["output"] or "(no output)"
            part, cut = excerpt(out_text, s["check"].get("match"))
            see += part
            if cut:
                see += f'<details><summary>All {len(out_text.splitlines())} lines</summary><pre class="out">{html.escape(out_text)}</pre></details>'
        say.append(f'<div class="more">{more}</div>')
        rows.append(f'<section class="row" id="{sid}"><div class="say">{"".join(say)}</div><div class="see">{see}</div></section>')
    if bad:
        raise S.Problems("\n".join(bad))
    total = len(spec["steps"])
    facts = [f"Claude did {total - manual - given} of the {total} steps on {cap['when']}."]
    if given:
        facts.append(f"A person supplied the screenshot for {given}.")
    if manual:
        facts.append(f"Nobody did the steps with the label \"not verified\" ({manual}).")
    facts += [f"Version of {v['name']}: {v['version']}." for v in cap["versions"]]
    needs = "".join(f"<li>{rich(x)}</li>" for x in spec.get("needs", []))
    undo = "".join(f"<li>{rich(x['do'])}{command(x['cmd']) if x.get('cmd') else ''}</li>" for x in spec.get("undo", []))
    fill = {
        "TITLE": html.escape(spec["title"]), "RESULT": rich(spec["result"]),
        "FACTS": html.escape(" ".join(facts)),
        "FINDING": finding(spec["finding"]) if "finding" in spec else "",
        "NEEDS": f'<div class="box needs"><h2>Prerequisites</h2><ul>{needs}</ul></div>' if needs else "",
        "STEPS": "\n".join(rows),
        "UNDO": f'<div class="box undo"><h2>Undo</h2><p>Nobody did these steps for this guide.</p><ol>{undo}</ol></div>' if undo else "",
        "TOC": "".join(f'<li><a href="#{m["id"]}"><b>{m["id"][2:].lstrip("0")}</b><span>{html.escape(m["title"])}</span></a></li>' for m in meta),
    }
    page = pathlib.Path(__file__).resolve().with_name("template.html").read_text(encoding="utf-8")
    page = re.sub(r"@@([A-Z]+)@@", lambda m: fill[m[1]], page)
    pathlib.Path(out).write_text(page, encoding="utf-8")
    print(f"{out}: {total} steps, {manual} not verified, {len(page) // 1024} KB")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        build(sys.argv[1], sys.argv[2])
    except S.Problems as e:
        sys.exit(f"walkthrough: build failed, nothing written\n{e}")
