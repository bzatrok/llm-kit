// Drives one headless Chrome for capture.py. One JSON request per line on stdin, one JSON reply per line on stdout.
// No packages: Chrome DevTools Protocol over Node's own WebSocket (Node 22+). Usage: browser.mjs <path to Chrome>
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';

const sleep = ms => new Promise(r => setTimeout(r, ms));
const profile = mkdtempSync(join(tmpdir(), 'walkthrough-chrome-'));
const chrome = spawn(process.argv[2], ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
  '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });
chrome.on('error', e => { console.error(`Chrome: ${e.message}`); process.exit(1); });

async function socket() {
  for (let i = 0; i < 100; i++) {
    try {
      const [port, path] = readFileSync(join(profile, 'DevToolsActivePort'), 'utf8').trim().split('\n');
      const ws = new WebSocket(`ws://127.0.0.1:${port}${path}`);
      await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = no; });
      return ws;
    } catch { await sleep(100); }
  }
  throw new Error('Chrome did not start');
}
const ws = await socket();
let seq = 0;
const waiting = new Map();
ws.onmessage = m => {
  const d = JSON.parse(m.data);
  if (!d.id) return;
  const w = waiting.get(d.id); waiting.delete(d.id);
  d.error ? w.no(new Error(d.error.message)) : w.ok(d.result);
};
const cdp = (method, params = {}, sessionId) => new Promise((ok, no) => {
  const id = ++seq; waiting.set(id, { ok, no });
  ws.send(JSON.stringify({ id, method, params, sessionId }));
});

const pages = new Map(); // name -> { sid, w, h }
async function page(name, w, h) {
  let p = pages.get(name);
  if (!p) {
    const { targetId } = await cdp('Target.createTarget', { url: 'about:blank' });
    const { sessionId } = await cdp('Target.attachToTarget', { targetId, flatten: true });
    p = { sid: sessionId }; pages.set(name, p);
    await cdp('Page.enable', {}, p.sid);
  }
  if (w && (p.w !== w || p.h !== h)) {
    p.w = w; p.h = h;
    await cdp('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 2, mobile: false }, p.sid);
  }
  return p;
}
async function run(p, fn, ...args) {
  const r = await cdp('Runtime.evaluate', { expression: `(${fn})(...${JSON.stringify(args)})`, awaitPromise: true, returnByValue: true }, p.sid);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
}
async function until(what, ms, test) {
  const end = Date.now() + ms;
  for (;;) {
    let v; try { v = await test(); } catch { v = null; }
    if (v) return v;
    if (Date.now() > end) throw new Error(`timed out waiting for ${what}`);
    await sleep(150);
  }
}
async function go(p, url) {
  const r = await cdp('Page.navigate', { url }, p.sid);
  if (r.errorText) throw new Error(`${url}: ${r.errorText}`);
  await until('the page to load', 20000, () => run(p, () => document.readyState === 'complete' && location.href !== 'about:blank'));
}
// The grey boxes are part of the PNG: nothing under them is in the file.
async function shoot(p, boxes, out) {
  await run(p, bs => {
    const layer = document.createElement('div'); layer.id = '__mask';
    for (const b of bs) {
      const d = document.createElement('div');
      d.style.cssText = `position:fixed;z-index:2147483647;background:#777;border-radius:3px;left:${b.x}px;top:${b.y}px;width:${b.w}px;height:${b.h}px`;
      layer.append(d);
    }
    document.documentElement.append(layer);
  }, boxes);
  const { data } = await cdp('Page.captureScreenshot', { format: 'png' }, p.sid);
  await run(p, () => document.getElementById('__mask').remove());
  writeFileSync(out, Buffer.from(data, 'base64'));
}
// left and y place the number, box is the outline around the target. All are fractions of the picture.
const place = (p, m, b, left = b.x) => ({ y: (b.y + b.h / 2) / p.h, left: left / p.w, label: m.label,
  box: [(b.x - 3) / p.w, (b.y - 2) / p.h, (b.w + 6) / p.w, (b.h + 4) / p.h] });

const XTERM = `<!doctype html><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/@xterm/xterm@5.5.0/css/xterm.css" integrity="sha384-8Xk9wy/gzEDUKrXtrmCFa2bBuK3BpjpDuL/p0SeKQX19Khl/M+lHOgD/CyYf7efP" crossorigin="anonymous">
<script src="https://unpkg.com/@xterm/xterm@5.5.0/lib/xterm.js" integrity="sha384-M169f14mRZOXm3hD/v2Ti0ThIT/RnAQagXA9nlE15yHAtrW19gdePJh/HaTzUOe/" crossorigin="anonymous"></script>
<style>body{margin:0;background:#16181d;padding:12px 12px 12px 80px;width:max-content}</style><div id="t"></div>`;
const terms = new Map();
const ops = {
  // ---- terminal: a real xterm.js fed with the bytes of a pty
  async term_open({ id, cols, rows }) {
    const p = await page('term:' + id, 1200, 800);
    const file = join(profile, `term-${terms.size}.html`);
    writeFileSync(file, XTERM);
    await go(p, 'file://' + file);
    const size = await run(p, async (cols, rows) => {
      if (!window.Terminal) throw new Error('xterm.js did not load (network needed)');
      const t = window.T = new Terminal({ cols, rows, fontSize: 14, fontFamily: 'Menlo, monospace', scrollback: 0,
        theme: { background: '#16181d', foreground: '#e6e7ea' } });
      window.back = ''; t.onData(d => { window.back += d; });
      t.open(document.getElementById('t'));
      await new Promise(r => setTimeout(r, 200));
      const b = document.querySelector('.xterm-screen').getBoundingClientRect();
      return { w: Math.ceil(b.width) + 92, h: Math.ceil(b.height) + 24 };
    }, cols, rows);
    await page('term:' + id, size.w, size.h);
    terms.set(id, p);
    return {};
  },
  async term_feed({ id, data }) {
    return run(terms.get(id), async b64 => {
      await new Promise(r => T.write(Uint8Array.from(atob(b64), c => c.charCodeAt(0)), r));
      const b = T.buffer.active, lines = [];
      for (let y = 0; y < T.rows; y++) lines.push(b.getLine(b.viewportY + y)?.translateToString(true) ?? '');
      const reply = back; back = '';
      return { text: lines.join('\n'), reply };
    }, data);
  },
  async term_shot({ id, markers, masks, out }) {
    const p = terms.get(id);
    const find = list => run(p, list => {
      const s = document.querySelector('.xterm-screen').getBoundingClientRect(), b = T.buffer.active;
      const cw = s.width / T.cols, ch = s.height / T.rows, found = list.map(() => []);
      for (let y = 0; y < T.rows; y++) {
        const line = b.getLine(b.viewportY + y); if (!line) continue;
        let str = ''; const col = [];
        for (let x = 0; x < T.cols; x++) {
          const c = line.getCell(x); if (!c.getWidth()) continue;
          const v = c.getChars() || ' '; for (let i = 0; i < v.length; i++) col.push(x); str += v;
        }
        list.forEach((q, i) => { for (const m of str.matchAll(new RegExp(q, 'g'))) if (m[0]) {
          const x0 = col[m.index], x1 = col[m.index + m[0].length - 1] + 1;
          found[i].push({ x: s.left + x0 * cw, y: s.top + y * ch, w: (x1 - x0) * cw, h: ch });
        } });
      }
      return found;
    }, list);
    const hits = (await find(markers.map(m => m.text))).map(f => f[0]);
    hits.forEach((h, i) => { if (!h) throw new Error(`marker text is not on the screen: ${markers[i].text}`); });
    await shoot(p, (await find(masks)).flat(), out);
    // The numbers stand in the margin, so they cover no text. Two columns, for targets on the same or the next line.
    const cols = [[], []];
    return { markers: hits.map((h, i) => {
      const c = cols.findIndex(ys => ys.every(y => Math.abs(y - h.y) >= 1.9 * h.h));
      if (c < 0) throw new Error(`marker ${i + 1} (${markers[i].label}) is too close to two others: split the step`);
      cols[c].push(h.y);
      return place(p, markers[i], h, c ? 74 : 38);
    }) };
  },
  // ---- web pages
  async web({ id, url, actions, wait_for, width, height, markers, masks, mask_selectors, out }) {
    const p = await page('web:' + id, width, height);
    if (url) await go(p, url);
    const rect = sel => run(p, sel => {
      const e = document.querySelector(sel); if (!e) return null;
      const r = e.getBoundingClientRect(); return r.width ? { x: r.x, y: r.y, w: r.width, h: r.height } : null;
    }, sel);
    const show = sel => run(p, sel => document.querySelector(sel)?.scrollIntoView({ block: 'nearest', behavior: 'instant' }), sel);
    for (const a of actions) {
      const sel = a.click || a.fill;
      await until(sel, 10000, () => rect(sel));
      await show(sel);
      const b = await rect(sel), at = { x: b.x + b.w / 2, y: b.y + b.h / 2, button: 'left', clickCount: 1 };
      await cdp('Input.dispatchMouseEvent', { type: 'mousePressed', ...at }, p.sid);
      await cdp('Input.dispatchMouseEvent', { type: 'mouseReleased', ...at }, p.sid);
      if (a.fill) {
        await run(p, sel => document.querySelector(sel).select?.(), sel);
        await cdp('Input.insertText', { text: a.value }, p.sid);
      }
    }
    const text = () => run(p, () => document.body.innerText + '\n' + [...document.querySelectorAll('input,textarea')]
      .filter(e => e.type !== 'password').map(e => e.value).join('\n'));
    await until(`/${wait_for}/ on the page`, 20000, async () => new RegExp(wait_for).test(await text()));
    if (markers.length) await show(markers[0].selector);
    await sleep(300);
    const hits = [];
    for (const m of markers) hits.push(await until(`the marker ${m.selector}`, 3000, () => rect(m.selector)));
    const boxes = await run(p, (masks, sels) => {
      const out = [], add = r => { if (r.width) out.push({ x: r.x - 2, y: r.y - 1, w: r.width + 4, h: r.height + 2 }); };
      const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (walk.nextNode()) for (const q of masks) for (const m of walk.currentNode.data.matchAll(new RegExp(q, 'g'))) if (m[0]) {
        const r = document.createRange(); r.setStart(walk.currentNode, m.index); r.setEnd(walk.currentNode, m.index + m[0].length);
        [...r.getClientRects()].forEach(add);
      }
      document.querySelectorAll('input,textarea').forEach(e => { if (masks.some(q => new RegExp(q).test(e.value))) add(e.getBoundingClientRect()); });
      sels.forEach(s => document.querySelectorAll(s).forEach(e => add(e.getBoundingClientRect())));
      return out;
    }, masks, mask_selectors);
    await shoot(p, boxes, out);
    return { text: await text(), markers: hits.map((h, i) => place(p, markers[i], h)) };
  },
  // ---- a screenshot that the user made: burn the mask boxes in, write a clean PNG without metadata
  async image({ data, mime, boxes, out }) {
    const p = await page('image', 800, 600);
    const file = join(profile, 'image.html');
    writeFileSync(file, `<!doctype html><style>body{margin:0}img{display:block}</style><img src="data:${mime};base64,${data}">`);
    await go(p, 'file://' + file);
    const n = await run(p, async () => { const i = document.images[0]; await i.decode(); i.style.width = i.naturalWidth / 2 + 'px'; return { w: i.naturalWidth, h: i.naturalHeight }; });
    await page('image', Math.ceil(n.w / 2), Math.ceil(n.h / 2));
    await shoot(p, boxes.map(([x, y, w, h]) => ({ x: x * p.w, y: y * p.h, w: w * p.w, h: h * p.h })), out);
    return {};
  },
};

for await (const line of createInterface({ input: process.stdin })) {
  const { op, ...args } = JSON.parse(line);
  let reply;
  try { reply = { ok: true, ...(await ops[op](args)) }; } catch (e) { reply = { ok: false, error: e.message }; }
  process.stdout.write(JSON.stringify(reply) + '\n');
}
const gone = new Promise(r => chrome.once('exit', r));
chrome.kill();
await Promise.race([gone, sleep(3000)]);
rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
process.exit(0);
