"""Reads and checks steps.json. Shared by capture.py and build.py."""
import hashlib
import json
import pathlib
import re

TOP = {"title", "finding", "result", "needs", "versions", "mask", "env", "steps", "undo"}
STEP = {"title", "do", "why", "see", "check", "ifnot", "action", "markers", "manual"}
ACTION = {
    "run": {"type", "cmd", "timeout"},
    "tui": {"type", "session", "cmd", "send", "cols", "rows", "timeout"},
    "supplied": {"type", "file", "mask_boxes"},
    "web": {"type", "session", "url", "actions", "width", "height", "mask_selectors"},
}
CHECK = {"text", "match", "exit"}
FINDING = ("severity", "software", "affected", "tested", "scope", "impact", "fix")  # all required
FINDING_LISTS = ("ids", "conditions", "refs")  # optional, as are rated_by and fixed
SEVERITY = ("Critical", "High", "Medium", "Low", "Info")


class Problems(Exception):
    pass


def load(path):
    path = pathlib.Path(path).resolve()
    spec = json.loads(path.read_text(encoding="utf-8"))
    bad = []

    def keys(where, got, allowed):
        extra = set(got) - allowed
        if extra:
            bad.append(f"{where}: unknown key {', '.join(sorted(extra))}")

    def regex(where, value):
        try:
            re.compile(value)
        except re.error as e:
            bad.append(f"{where}: bad regex {value!r}: {e}")

    keys("spec", spec, TOP)
    for k in ("title", "result", "steps"):
        if not spec.get(k):
            bad.append(f"spec: {k} is empty")
    if "finding" in spec:
        f = spec["finding"]
        if not isinstance(f, dict):
            bad.append("finding: must be an object")
        else:
            keys("finding", f, {*FINDING, *FINDING_LISTS, "rated_by", "fixed"})
            for k in FINDING:
                if not isinstance(f.get(k), str) or not f[k].strip():
                    bad.append(f"finding: {k} is empty")
            if f.get("severity") and f["severity"] not in SEVERITY:
                bad.append(f"finding: severity must be one of {', '.join(SEVERITY)}")
            for k in ("rated_by", "fixed"):
                if k in f and (not isinstance(f[k], str) or not f[k].strip()):
                    bad.append(f"finding: {k} is empty")
            for k in FINDING_LISTS:
                if not isinstance(f.get(k, []), list) or not all(isinstance(x, str) and x.strip() for x in f.get(k, [])):
                    bad.append(f"finding: {k} must be a list of texts")
            if not all(re.fullmatch(r"https?://\S+", str(u)) for u in f.get("refs") or []):
                bad.append("finding: refs must be a list of http(s) addresses")
    for m in spec.get("mask", []):
        regex("mask", m)
    sessions = set()
    for n, s in enumerate(spec.get("steps", []), 1):
        w = f"step {n}"
        keys(w, s, STEP)
        for k in ("title", "do", "ifnot"):
            if not s.get(k):
                bad.append(f"{w}: {k} is empty")
        c = s.get("check") or {}
        keys(f"{w} check", c, CHECK)
        if not c.get("text"):
            bad.append(f"{w}: check.text is empty (how does the reader know that it worked?)")
        if s.get("manual"):
            if s.get("action") or s.get("markers"):
                bad.append(f"{w}: a manual step has no action and no markers")
            continue
        a = s.get("action") or {}
        kind = a.get("type")
        if kind not in ACTION:
            bad.append(f"{w}: action.type must be run, tui, web or supplied (or set \"manual\" to the reason why it was not run)")
            continue
        keys(f"{w} action", a, ACTION[kind])
        if kind == "supplied":
            if not re.fullmatch(r"[\w-]+\.(png|jpe?g)", a.get("file", "")):
                bad.append(f"{w}: action.file must be the name of a .png or .jpg in the supplied/ folder")
            if set(c) - {"text"}:
                bad.append(f"{w}: a supplied step is checked by eye, so check has only text")
            for b in a.get("mask_boxes", []):
                if len(b) != 4 or not all(0 <= v <= 1 for v in b):
                    bad.append(f"{w}: a mask box is [left, top, width, height], each from 0 to 1")
            for m in s.get("markers", []):
                if set(m) - {"pick"} != {"left", "y", "label"} or not (0 <= m["left"] <= 1 and 0 <= m["y"] <= 1):
                    bad.append(f"{w}: a supplied marker has left and y (0 to 1) and label")
        elif kind == "run":
            if not a.get("cmd"):
                bad.append(f"{w}: action.cmd is empty")
            if "match" not in c and "exit" not in c:
                bad.append(f"{w}: check needs match or exit")
            if s.get("markers"):
                bad.append(f"{w}: markers need a screenshot (tui or web)")
        else:
            if not c.get("match"):
                bad.append(f"{w}: check.match is empty")
            if "exit" in c:
                bad.append(f"{w}: check.exit is only for run")
            sid = (kind, a.get("session", "main"))
            if sid not in sessions and not a.get("cmd" if kind == "tui" else "url"):
                bad.append(f"{w}: the first step of a session needs {'cmd' if kind == 'tui' else 'url'}")
            sessions.add(sid)
            field = "text" if kind == "tui" else "selector"
            for m in s.get("markers", []):
                if set(m) - {"pick"} != {field, "label"} or not all(m.values()):
                    bad.append(f"{w}: a {kind} marker has exactly {field} and label")
                elif kind == "tui":
                    regex(f"{w} marker", m["text"])
            for x in a.get("actions", []):
                if set(x) not in ({"click"}, {"fill", "value"}):
                    bad.append(f"{w}: a web action is {{click}} or {{fill, value}}")
        if c.get("match"):
            regex(f"{w} check", c["match"])
    if bad:
        raise Problems("\n".join(bad))
    return spec


def fingerprint(spec, n):
    """Changes when anything that affects the captures up to step n changes: earlier steps set up later ones."""
    parts = [spec.get("env"), spec.get("mask")]
    for s in spec["steps"][:n]:
        marks = s.get("markers") and [{k: v for k, v in m.items() if k != "pick"} for m in s["markers"]]  # pick only changes the page
        parts.append([s.get("action"), {k: v for k, v in s["check"].items() if k != "text"}, marks, bool(s.get("manual"))])
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:16]
