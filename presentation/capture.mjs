// Photographs the running app (http://localhost:8321) for the deck. Nothing in the page is changed.
// usage: node capture.mjs <folder with node_modules/playwright-core> <output folder>
import { createRequire } from "module"; import fs from "fs"; import path from "path";
const [deps, out] = process.argv.slice(2), { chromium } = createRequire(path.join(deps, "package.json"))("playwright-core");
const root = path.join(process.env.HOME, "Library/Caches/ms-playwright");
const exe = fs.readdirSync(root).filter((d) => /^chromium-\d+$/.test(d)).map((d) => path.join(root, d, "chrome-mac-arm64")).map((d) => { const a = fs.readdirSync(d).find((x) => x.endsWith(".app")); return path.join(d, a, "Contents/MacOS", a.replace(".app", "")); })[0];
const b = await chromium.launch({ executablePath: exe, args: ["--hide-scrollbars"] });
async function desk(scheme, id, w, h) {
  const p = await (await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 2, colorScheme: scheme })).newPage();
  await p.goto("http://localhost:8321/review"); await p.waitForSelector("#queue button");
  await p.selectOption("#split", "calib"); await p.waitForTimeout(500); await p.locator("#show-all").click();
  await p.locator(`#queue button:has-text("${id}")`).click(); await p.waitForLoadState("networkidle"); await p.waitForTimeout(400); return p;
}
const bring = (p, sel, top) => p.locator(sel).first().evaluate((e, t) => { const c = document.querySelector(".fields"); c.scrollTop += e.getBoundingClientRect().top - c.getBoundingClientRect().top - t; }, top);
const clip = async (p, name, a, z, pad = 14, height = 0) => { // from the top of one element to the bottom of another
  const A = await p.locator(a).first().boundingBox(), Z = await p.locator(z).last().boundingBox(), F = await p.locator(".fields").boundingBox();
  await p.screenshot({ path: `${out}/${name}.png`, clip: { x: F.x, y: A.y - pad, width: F.width, height: height || Z.y + Z.height - A.y + 2 * pad } });
};
{ const p = await desk("dark", "calib-0027", 1280, 720); const t = '[data-f="total_amount"]'; await p.locator(t).first().click(); await p.waitForTimeout(300); await bring(p, t, 90); await p.mouse.move(640, 5); await p.waitForTimeout(300);
  await p.screenshot({ path: `${out}/review_desk_blurred_invoice.png` });
  const q = await desk("dark", "calib-0027", 1280, 1000); await q.locator(t).first().click(); await q.waitForTimeout(300); await bring(q, t, 60); await q.mouse.move(640, 5); await q.waitForTimeout(300); await clip(q, "evidence_total_amount", t, ".checks", 10); }
{ const p = await desk("light", "calib-0017", 1280, 900); await p.mouse.move(640, 5); await p.waitForTimeout(300); await clip(p, "abstain_place_of_supply", "#summary", "#summary", 10, 320); }
{ const p = await desk("light", "calib-0022", 1280, 1000); await p.mouse.move(640, 5); await p.waitForTimeout(300); await clip(p, "words_disagree_with_figures", "#summary", ".checks", 10); }
await b.close();
