// Renders the film frame by frame. usage: node render.mjs <deps> <clips folder> <out folder> [workers] [--at 1.5,7,12]
import { createRequire } from "module"; import http from "http"; import fs from "fs"; import path from "path"; import { fileURLToPath } from "url";
const [d0, c0, o0, nw = "4", flag, at] = process.argv.slice(2), [deps, clips, outDir] = [d0, c0, o0].map((x) => path.resolve(x)), here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, "../..");
const { chromium } = createRequire(path.join(deps, "package.json"))("playwright-core");
const type = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".jpg": "image/jpeg", ".png": "image/png", ".woff2": "font/woff2" };
const srv = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split("?")[0]), base = u.startsWith("/clips/") ? clips : root, f = path.join(base, u.startsWith("/clips/") ? u.slice(7) : u); if (!f.startsWith(base) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { "Content-Type": type[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(r); });
await new Promise((k) => srv.listen(0, "127.0.0.1", k)); const url = `http://127.0.0.1:${srv.address().port}/demo/film/film.html`;
const TL = JSON.parse(fs.readFileSync(path.join(here, "timeline.json"))), total = Math.round(TL.total * TL.fps); fs.mkdirSync(outDir, { recursive: true });
const cache = path.join(process.env.HOME, "Library/Caches/ms-playwright"), sh = fs.readdirSync(cache).find((d) => d.startsWith("chromium_headless_shell")), exe = path.join(cache, sh, "chrome-headless-shell-mac-arm64/chrome-headless-shell");
const list = flag === "--at" ? at.split(",").map((x) => Math.round(+x * TL.fps)) : [...Array(total).keys()]; let i = 0, bad = 0; const t0 = Date.now();
await Promise.all([...Array(+nw)].map(async () => {
  const b = await chromium.launch({ executablePath: exe }), p = await b.newPage({ viewport: { width: 1920, height: 1080 } }); p.on("pageerror", (e) => { bad++; console.log("ERR", e.message); });
  await p.goto(url); await p.evaluate(() => window.ready);
  while (i < list.length) { const f = list[i++]; await p.evaluate((t) => window.seek(t), f / TL.fps); await p.screenshot({ path: path.join(outDir, `${String(f).padStart(5, "0")}.jpg`), type: "jpeg", quality: 96 }); if (f % 600 === 0) console.log(f, ((Date.now() - t0) / 1000).toFixed(0) + "s"); }
  await b.close();
}));
console.log("rendered", list.length, "in", ((Date.now() - t0) / 1000).toFixed(0) + "s, errors", bad); process.exit(bad ? 1 : 0);
