// Films the real app (demo/film/app_copy.py on port 8399). The page is driven with real mouse input, one film frame at a time,
// and photographed at twice its size. Nothing in the page is changed except that a drawn pointer is added.
// usage: node record.mjs <deps folder> <output folder> [clip ...]
import { createRequire } from "module"; import fs from "fs"; import path from "path"; import { fileURLToPath } from "url";
const [deps, outRoot, ...only] = process.argv.slice(2), here = path.dirname(fileURLToPath(import.meta.url));
const { chromium } = createRequire(path.join(deps, "package.json"))("playwright-core");
const TL = JSON.parse(fs.readFileSync(path.join(here, "timeline.json"))), FPS = TL.fps, BASE = "http://localhost:8399";
const scene = (id) => TL.scenes.find((s) => s.id === id), line = (id) => TL.lines.find((l) => l.id === id);
const word = (id, w, n = 0) => { const m = line(id).words.filter((x) => x[0].toLowerCase().startsWith(w.toLowerCase())); if (!m[n]) throw new Error(`no word ${w} in ${id}`); return m[n][1]; };
const ease = (x) => x < .5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2;
const exe = fs.readdirSync(path.join(process.env.HOME, "Library/Caches/ms-playwright")).filter((d) => /^chromium-\d+$/.test(d)).map((d) => path.join(process.env.HOME, "Library/Caches/ms-playwright", d, "chrome-mac-arm64")).map((d) => { const a = fs.readdirSync(d).find((x) => x.endsWith(".app")); return path.join(d, a, "Contents/MacOS", a.replace(".app", "")); })[0];

async function open(url) {
  const browser = await chromium.launch({ executablePath: exe, headless: true, args: ["--use-angle=metal", "--enable-gpu", "--hide-scrollbars"] });
  const page = await (await browser.newContext({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2, colorScheme: "dark" })).newPage();
  page.on("pageerror", (e) => console.log("PAGE ERROR", e.message));
  await page.clock.install(); await page.goto(BASE + url);
  return { browser, page, mouse: [1180, 520] };
}
async function pointer(st) {
  await st.page.evaluate(([x, y]) => {
    if (document.getElementById("film-pointer")) return;
    const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), p = document.createElementNS(ns, "path");
    s.id = "film-pointer"; s.setAttribute("viewBox", "0 0 24 24"); p.setAttribute("d", "M5 2.500l13.500 11.300-6.200.7 3.500 6.800-2.700 1.300-3.400-6.900L5 20z"); s.append(p);
    for (const [k, v] of Object.entries({ position: "fixed", left: "0", top: "0", width: "26px", height: "26px", zIndex: 99, pointerEvents: "none", fill: "#fff", stroke: "#0b0d0c", strokeWidth: "1.300", filter: "drop-shadow(0 2px 3px #0008)" })) s.style[k] = v;
    document.body.append(s); window.__p = (x, y, d) => { s.style.transform = `translate(${x - 5}px,${y - 3}px) scale(${d ? .86 : 1})`; }; window.__p(x, y);
  }, st.mouse);
}
class Clip {
  constructor(st, name, start, end, live = false) { Object.assign(this, { st, name, start, live, n: Math.round((end - start) * FPS), map: [], shots: 0, dirty: true, rects: {} }); this.dir = path.join(outRoot, name); fs.rmSync(this.dir, { recursive: true, force: true }); fs.mkdirSync(this.dir, { recursive: true }); }
  get now() { return this.start + this.map.length / FPS; }
  async tick() {
    if (this.map.length >= this.n) return;
    await this.st.page.clock.runFor(33);
    if (this.dirty || this.live) { await this.st.page.screenshot({ path: path.join(this.dir, `${this.shots}.jpg`), type: "jpeg", quality: 94 }); this.shots++; this.dirty = false; }
    this.map.push(this.shots - 1);
  }
  async until(t) { while (this.now < t && this.map.length < this.n) await this.tick(); }
  async settle(k = 7) { await this.st.page.waitForLoadState("networkidle"); for (let i = 0; i < k; i++) { this.dirty = true; await this.tick(); } }
  async move(x, y, dur = .7) {
    const [x0, y0] = this.st.mouse, n = Math.max(2, Math.round(dur * FPS)), bend = Math.hypot(x - x0, y - y0) * .06;
    for (let i = 1; i <= n; i++) { const e = ease(i / n), b = Math.sin(Math.PI * e) * bend, px = x0 + (x - x0) * e, py = y0 + (y - y0) * e - b; await this.st.page.mouse.move(px, py); await this.st.page.evaluate(([a, c]) => window.__p(a, c), [px, py]); this.dirty = true; await this.tick(); }
    this.st.mouse = [x, y];
  }
  async box(sel) { const b = await this.st.page.locator(sel).first().boundingBox(); if (!b) throw new Error("not visible: " + sel); return b; }
  async click(sel, dur = .7, ax = .5, ay = .5) {
    const b = await this.box(sel), x = b.x + b.width * ax, y = b.y + b.height * ay; await this.move(x, y, dur);
    await this.st.page.evaluate(([a, c]) => window.__p(a, c, 1), [x, y]); this.dirty = true; await this.tick(); await this.tick();
    await this.st.page.mouse.click(x, y); await this.st.page.evaluate(([a, c]) => window.__p(a, c), [x, y]); await this.settle();
  }
  async scroll(sel, to, dur = .9) { // sel null = the page itself
    const from = await this.st.page.evaluate((s) => s ? document.querySelector(s).scrollTop : scrollY, sel), n = Math.round(dur * FPS);
    for (let i = 1; i <= n; i++) { await this.st.page.evaluate(([s, y]) => { if (s) document.querySelector(s).scrollTop = y; else scrollTo(0, y); }, [sel, from + (to - from) * ease(i / n)]); this.dirty = true; await this.tick(); }
  }
  async bring(sel, scroller, top, dur) { const y = await this.st.page.locator(sel).first().evaluate((e, [s, t]) => { const c = document.querySelector(s); return Math.max(0, Math.min(c.scrollHeight - c.clientHeight, c.scrollTop + e.getBoundingClientRect().top - c.getBoundingClientRect().top - t)); }, [scroller, top]); await this.scroll(scroller, y, dur); }
  async note(name, sel) { const b = await this.box(sel); this.rects[name] = [b.x, b.y, b.width, b.height].map((v) => Math.round(v * 10) / 10); }
  async end() { await this.until(this.start + this.n / FPS); fs.writeFileSync(path.join(this.dir, "clip.json"), JSON.stringify({ start: this.start, fps: FPS, map: this.map, rects: this.rects })); console.log(this.name, this.map.length, "frames,", this.shots, "shots", JSON.stringify(this.rects)); }
}
const doc = (id) => `#queue button:has-text("${id}")`, F = (f) => `[data-f="${f}"]`, READS = ".reads", panel = ".fields";
async function desk() { const st = await open("/review"); await st.page.waitForSelector("#queue button"); await st.page.waitForLoadState("networkidle"); await st.page.clock.runFor(200); await pointer(st); return st; }
async function jump(st, id) { await st.page.locator(doc(id)).click(); await st.page.waitForLoadState("networkidle"); await st.page.evaluate((i) => [...document.querySelectorAll("#queue button")].find((b) => b.textContent.includes(i)).scrollIntoView({ block: "center" }), id); await st.page.mouse.move(...st.mouse); await st.page.waitForTimeout(250); }

const isOpen = (c, f) => c.st.page.locator(F(f)).first().evaluate((e) => !!(e.closest("li") || e.parentElement).querySelector(".reads"));
const show = async (c, f, dur = .6, top = 90) => { const b = await c.box(F(f)); if (b.y < 110 || b.y > 740) await c.bring(F(f), panel, 420, .5); if (!(await isOpen(c, f))) await c.click(F(f), dur, .35); await c.bring(F(f), panel, top, .5); };
const jobs = {
  async desk() {     // calib-0273: four values accepted, one misread the same way three times
    const st = await desk(), S = scene("s3"); await jump(st, "calib-0268"); st.mouse = [150, 640];
    const c = new Clip(st, "desk", S.start, S.end); await c.until(S.start + .5); await c.click(doc("calib-0273"), .9, .4);
    await c.until(word("s3_1", "again") - 1.5); await show(c, "supplier_gstin", .7); await c.note("supplierReads", READS);
    await c.until(line("s3_2").start - 1.0); await c.click(F("supplier_gstin"), .4, .35); await c.bring(".group.done", panel, 120, .7); await c.note("done", ".group.done");
    await c.until(line("s3_3").start - .1); await c.scroll(panel, 0, .7); await show(c, "buyer_gstin", .5, 150); await c.note("reads", READS); await c.note("bad", ".checks .bad"); await c.note("checks", ".checks"); await c.move(1500, 640, .5); await c.end(); await st.browser.close();
  },
  async conflict() { // calib-0022: read correctly, but the page contradicts itself
    const st = await desk(), S = scene("s4"); await jump(st, "calib-0020"); st.mouse = [150, 640];
    const c = new Clip(st, "conflict", S.start, S.end); await c.tick(); await c.click(doc("calib-0022"), .5, .4); await show(c, "total_amount", .5); await c.note("reads", READS); await c.note("bad", ".checks .bad"); await c.move(1500, 700, .5); await c.end(); await st.browser.close();
  },
  async difficult_case() {
    const st = await desk(), S = scene("s6"); await jump(st, "calib-0022"); st.mouse = [150, 640];
    const c = new Clip(st, "difficult_case", S.start, S.end); await c.tick(); await c.click(doc("calib-0027"), .6, .4);
    await c.until(word("s6_1", "reads") - 1.2); await show(c, "total_amount", .5);
    await c.note("reads", READS); await c.note("r1", ".reads .kv_schema"); await c.note("r2", ".reads .ocr3_targeted"); await c.note("r3", ".reads .ocr3_crop"); await c.note("b1", ".checks .bad >> nth=0"); await c.note("b2", ".checks .bad >> nth=1"); await c.move(1520, 760, .5); await c.end(); await st.browser.close();
  },
  async planted() {  // calib-0036: a printed instruction to software
    const st = await desk(), S = scene("s7"); await jump(st, "calib-0034"); st.mouse = [150, 640];
    const c = new Clip(st, "planted", S.start, S.end); await c.tick(); await c.click(doc("calib-0036"), .6, .4); await c.settle(3);
    await c.until(line("s7_2").start - .9); await show(c, "total_amount", .6, 330); await c.scroll(panel, 0, .3); await c.note("alert", ".fields >> text=This page contains text"); await c.note("total", F("total_amount")); await c.note("reads", READS); await c.move(1540, 780, .5); await c.end(); await st.browser.close();
  },
};
await Promise.all(Object.entries(jobs).filter(([k]) => !only.length || only.includes(k)).map(([k, f]) => f().catch((e) => { console.log("FAILED", k, e.message); process.exitCode = 1; })));
process.exit();
