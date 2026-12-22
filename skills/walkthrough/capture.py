#!/usr/bin/env python3
"""Run every step of steps.json in a new, empty work folder and capture what happened.

Usage: capture.py <steps.json> [--keep]

Writes shots/<n>.png and captured.json next to the spec. Stops at the first step whose
check fails: the later steps depend on it. A step that waits for a user screenshot does not stop the run. --keep leaves the work folder in place.
The commands run as you, with your home folder. Read them before you run this.
"""
import argparse
import base64
import datetime
import fcntl
import hashlib
import json
import os
import pathlib
import pty
import re
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import spec as S  # noqa: E402

HOME = str(pathlib.Path.home())
SECRETS = [r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", r"\b(?:ghp|gho|ghs|github_pat|glpat|xox[abp])[-_][\w-]{10,}", r"\bsk-[\w-]{16,}",
           r"\bAKIA[0-9A-Z]{16}\b", r"\beyJ[\w-]{10,}\.[\w-]+\.[\w-]+", r"(?i:bearer) [\w.~+/-]{12,}"]
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
KEYS = {"<enter>": "\r", "<esc>": "\x1b", "<tab>": "\t", "<up>": "\x1b[A", "<down>": "\x1b[B", "<ctrl-c>": "\x03", "<ctrl-d>": "\x04"}


class Failed(Exception):
    pass


class Helper:
    """The Chrome process, started on the first screenshot."""
    def __init__(self, chrome):
        self.p, self.chrome = None, chrome

    def __call__(self, op, **args):
        if not self.p:
            self.p = subprocess.Popen(["node", str(pathlib.Path(__file__).resolve().with_name("browser.mjs")), self.chrome],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.p.stdin.write(json.dumps({"op": op, **args}) + "\n")
        self.p.stdin.flush()
        line = self.p.stdout.readline()
        if not line:
            raise Failed("the browser helper stopped (is Chrome installed? give its path with --chrome)")
        r = json.loads(line)
        if not r.pop("ok"):
            raise Failed(r["error"])
        return r

    def close(self):
        if self.p:
            self.p.stdin.close()
            self.p.wait(timeout=15)


class Tui:
    """A program in a real pty. Its bytes go to xterm.js, and the answers of xterm.js go back to it."""
    def __init__(self, sid, a, env, cwd, helper):
        self.sid, self.helper, self.text = sid, helper, ""
        cols, rows = a.get("cols", 110), a.get("rows", 32)
        helper("term_open", id=sid, cols=cols, rows=rows)
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.chdir(cwd)
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
            os.execve("/bin/bash", ["/bin/bash", "--noprofile", "--norc", "-c", a["cmd"]], env)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def pump(self, seconds):
        """Feeds output for this long. Returns True when something arrived."""
        end, got = time.time() + seconds, False
        while (left := end - time.time()) > 0:
            if not select.select([self.fd], [], [], left)[0]:
                break
            try:
                data = os.read(self.fd, 65536)
            except OSError:
                data = b""
            if not data:
                time.sleep(max(0, left))
                break
            got = True
            r = self.helper("term_feed", id=self.sid, data=base64.b64encode(data).decode())
            self.text = r["text"]
            if r["reply"]:
                os.write(self.fd, r["reply"].encode())
        return got

    def wait(self, match, timeout):
        end = time.time() + timeout
        while time.time() < end:
            self.pump(0.4)
            if re.search(match, self.text):
                for _ in range(10):  # let the screen settle
                    if not self.pump(0.5):
                        break
                return bool(re.search(match, self.text))
        return False

    def send(self, items):
        for x in items:
            if m := re.fullmatch(r"<wait (.+)>", x):
                if not self.wait(m[1], 30):
                    raise Failed(f"timed out waiting for /{m[1]}/. The screen:\n{self.text}")
                continue
            os.write(self.fd, KEYS.get(x, x).encode())
            self.pump(0.4)

    def close(self):
        for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(self.pid, sig)  # pty.fork made this pid the leader of its own group
            except (ProcessLookupError, PermissionError):
                pass
            for _ in range(20):
                try:
                    if os.waitpid(self.pid, os.WNOHANG)[0]:
                        return os.close(self.fd)
                except ChildProcessError:
                    return
                time.sleep(0.1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--chrome", default="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    args = ap.parse_args()
    try:
        spec = S.load(args.spec)
    except S.Problems as e:
        sys.exit(f"walkthrough: the spec has problems\n{e}")
    base = pathlib.Path(args.spec).resolve().parent
    shots = base / "shots"
    shots.mkdir(exist_ok=True)
    work = os.path.realpath(tempfile.mkdtemp(prefix="walkthrough-", dir="/tmp"))
    # A short, known environment: the steps must not work only because of what your shell exports.
    env = {k: os.environ[k] for k in ("HOME", "PATH", "USER", "LOGNAME", "SHELL", "LANG", "TMPDIR") if k in os.environ}
    env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "WORK": work, "SPEC_DIR": str(base)})
    env.update({k: v.replace("$WORK", work) for k, v in spec.get("env", {}).items()})
    user = os.environ.get("USER", "")
    masks = SECRETS + [re.escape(HOME)] + ([rf"\b{re.escape(user)}\b"] if len(user) > 2 else []) + spec.get("mask", [])

    def clean(text):
        text = ANSI.sub("", text).replace("\r\n", "\n").replace(str(base), "<guide folder>").replace(work, "<work folder>").replace(HOME, "~")
        for m in masks:
            text = re.sub(m, "[masked]", text)
        return text.rstrip()

    helper, tuis, done, error = Helper(args.chrome), {}, [], None
    versions = []
    n = 0
    try:
        for v in spec.get("versions", []):
            p = subprocess.run(["/bin/bash", "-c", v["run"]], cwd=work, env=env, capture_output=True, text=True, timeout=30)
            if p.returncode:
                raise Failed(f"version of {v['name']}: {clean(p.stdout + p.stderr)}")
            versions.append({"name": v["name"], "version": clean(p.stdout or p.stderr).split("\n")[0]})
        for n, s in enumerate(spec["steps"], 1):
            print(f"step {n}: {s['title']}", flush=True)
            rec = {"n": n, "fingerprint": S.fingerprint(spec, n)}
            if s.get("manual"):
                done.append({**rec, "manual": True})
                continue
            a, c, png = s["action"], s["check"], shots / f"{n:02}.png"
            began = time.time()
            if a["type"] == "supplied":
                src = base / "supplied" / a["file"]
                if not src.is_file():
                    rec["waiting"] = a["file"]
                    done.append(rec)
                    continue
                raw = src.read_bytes()
                helper("image", data=base64.b64encode(raw).decode(), mime="image/png" if src.suffix == ".png" else "image/jpeg",
                       boxes=a.get("mask_boxes", []), out=str(png))
                rec.update(shot=png.name, markers=s.get("markers", []), supplied=hashlib.sha256(raw).hexdigest()[:16])
            elif a["type"] == "run":
                p = subprocess.run(["/bin/bash", "-c", a["cmd"]], cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, errors="replace", timeout=a.get("timeout", 120))
                out = clean(p.stdout)
                rec.update(exit=p.returncode, output=out)
                if p.returncode != c.get("exit", 0):
                    raise Failed(f"exit code {p.returncode}, expected {c.get('exit', 0)}\n{out}")
                if c.get("match") and not re.search(c["match"], out):
                    raise Failed(f"the output does not match /{c['match']}/\n{out}")
            elif a["type"] == "tui":
                sid = a.get("session", "main")
                if a.get("cmd"):
                    if sid in tuis:
                        tuis.pop(sid).close()
                    tuis[sid] = Tui(sid, a, env, work, helper)
                t = tuis[sid]
                t.send(a.get("send", []))
                if not t.wait(c["match"], a.get("timeout", 45)):
                    raise Failed(f"the screen does not match /{c['match']}/. The screen:\n{clean(t.text)}")
                r = helper("term_shot", id=sid, markers=s.get("markers", []), masks=masks, out=str(png))
                rec.update(shot=png.name, markers=r["markers"], text=clean(t.text))
            else:
                r = helper("web", id=a.get("session", "main"), url=a.get("url", "").replace("$WORK", work), actions=a.get("actions", []),
                           wait_for=c["match"], width=a.get("width", 1100), height=a.get("height", 700), markers=s.get("markers", []),
                           masks=masks, mask_selectors=a.get("mask_selectors", []), out=str(png))
                rec.update(shot=png.name, markers=r["markers"], text=clean(r["text"]))
            rec["seconds"] = round(time.time() - began, 1)
            done.append(rec)
    except (Failed, subprocess.TimeoutExpired) as e:
        error = f"step {n} failed: {e}"
    finally:
        for t in tuis.values():
            t.close()
        helper.close()
        if args.keep:
            print(f"work folder: {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)
    (base / "captured.json").write_text(json.dumps({"when": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "versions": versions,
                                                    "error": clean(error) if error else None, "steps": done}, indent=2, ensure_ascii=False) + "\n")
    if error:
        sys.exit(f"walkthrough: {error}")
    for r in done:
        if r.get("waiting"):
            print(f"WAITING step {r['n']} ({spec['steps'][r['n'] - 1]['title']}): ask the user for supplied/{r['waiting']}")
    print(f"processed {len(done)} steps. Look at every file in {shots} before you build.")


if __name__ == "__main__":
    main()
