"use strict";
const $ = (i) => document.getElementById(i), NS = "http://www.w3.org/2000/svg";
const clamp = (x) => Math.max(0, Math.min(1, x)), mix = (a, b, e) => a + (b - a) * e;
const io = (x) => x < .5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2, out = (x) => 1 - (1 - x) ** 4;
const P = (t, a, d, f = out) => f(clamp((t - a) / d));                      // 0 to 1 from time a, lasting d
const set = (e, o, y = 0, s = 1) => { e.style.opacity = o; e.style.transform = `translateY(${y}px) scale(${s})`; };
const div = (cls, html, css = "", at) => { const d = document.createElement("div"); d.className = cls; d.innerHTML = html; d.style.cssText = css; at.append(d); return d; };
let TL, R, KIND, CL = {}, L, W, SC;
const FW = 1504, FH = 846;

// Camera: each key is [time, seconds to get there, x, y, width] in the app's own pixels; height follows from 16:9.
function camera(keys, t) {
  let v = keys[0].slice(2);
  for (const [a, d, ...n] of keys.slice(1)) { const e = P(t, a, d, io); v = v.map((x, i) => mix(x, n[i], e)); if (t < a) break; }
  const [x, y, w] = v, z = FW / w; $("cam").style.transform = `scale(${z}) translate(${-x}px,${-y}px)`; return z;
}
const svg = (tag, a) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); return e; };
const COL = { ok: "#57c98f", warn: "#ecb552", bad: "#ee6f60" };
function box(host, t, a, b, [x, y, w, h], c, pad = 5, sw = 2.4) {          // an outline that appears at a and leaves at b
  const o = P(t, a, .35) * (1 - P(t, b, .3)); if (o <= 0) return;
  const g = (1 - P(t, a, .5)) * 8 + pad; host.append(svg("rect", { x: x - g, y: y - g, width: w + 2 * g, height: h + 2 * g, rx: 7, stroke: COL[c], "stroke-width": sw, opacity: o }));
}
function wire(host, t, a, b, x1, y1, x2, y2, c, via) {                     // a line that draws itself from evidence to value
  const o = 1 - P(t, b, .3); if (t < a || o <= 0) return;
  const m = (x1 + x2) / 2, d = via ? `M${x1} ${y1} C${via} ${y1} ${via} ${y2} ${x2} ${y2}` : `M${x1} ${y1} C${m} ${y1} ${m} ${y2} ${x2} ${y2}`;
  const p = svg("path", { d, stroke: COL[c], "stroke-width": 2.4, opacity: o, pathLength: 1, "stroke-dasharray": `${P(t, a, .8, io)} 2` }); host.append(p);
  host.append(svg("circle", { cx: x1, cy: y1, r: 4.5, fill: COL[c], opacity: o * P(t, a, .2) }));
  host.append(svg("circle", { cx: x2, cy: y2, r: 4.5, fill: COL[c], opacity: o * P(t, a + .7, .2) }));
}
const word = (id, w, n = 0) => L[id].words.filter((x) => x[0].toLowerCase().startsWith(w.toLowerCase()))[n][1];

async function shot(clip, t) {
  const c = CL[clip], i = Math.max(0, Math.min(c.map.length - 1, Math.floor((t - c.start) * TL.fps + .001))), src = `/clips/${clip}/${c.map[i]}.jpg`;
  if ($("shot").getAttribute("src") !== src) { $("shot").src = src; await $("shot").decode(); }
}
const CHIPS = () => [
  [SC.s2.start + 4.6, SC.s2.end, "The running application", "ok"],
  [SC.s3.start + .3, L.s3_2.start - .2, "Review desk · 300 invoices read by Patram", "ok"], [L.s3_2.start, L.s3_3.start - .2, "Patram 1.5 perception", "ok"], [L.s3_3.start, SC.s3.end - .2, "Structured extraction", "ok"],
  [SC.s4.start + .3, L.s4_2.start - .2, "Deterministic validation", "ok"], [L.s4_2.start, L.s4_4.start - .2, "Cross-field consistency", "warn"], [L.s4_4.start, SC.s4.end - .2, "Evidence, not assumptions", "warn"],
  [SC.s5.start + .4, L.s5_3.start - .2, "Difficult documents", "warn"], [L.s5_3.start, L.s5_4.start - .2, "Targeted re-reading · Patram OCR 3.0", "warn"], [L.s5_4.start, L.s5_5.start - .4, "Uncertainty detected", "bad"],
  [L.s6_2.start - .3, L.s6_3.start - .2, "Abstain: no value is better than a guess", "bad"], [L.s6_3.start, SC.s6.end - .2, "No problem found: a person still confirms", "ok"],
  [SC.s7.start + .3, L.s7_2.start - .3, "Calibration set · 300 synthetic invoices", "ok"], [L.s7_2.start, L.s7_3.start - .3, "Calibration set · five cross-checkable fields", "ok"], [L.s7_3.start, SC.s7.end - .2, "Not proof yet", "warn"]];

function build() {
  const rows = [["Whole invoice", "27,54", "0", "bad"], ["Field alone", "27,54", "4", "bad"], ["Enlarged", "27,54", "4", "bad"], ["Printed on the page", "27,54", "1", "ok"]];
  rows.forEach(([a, b, d, c], i) => div("abs rd mono", `<span>${a}</span><b>₹${b}<em style="color:${COL[c]}">${d}</em></b>`, `top:${206 + i * 140 + (i === 3 ? 44 : 0)}px`, $("rows")));
  div("abs", "", "left:480px;width:960px;height:2px;top:650px;background:#39413c", $("rows"));
  [["Accept", "ok", "At least two readings agree, and no check fails.", "Locked until the rules are certified."], ["Send for review", "warn", "Something disagrees. A person gets the value and the evidence.", ""], ["Abstain", "bad", "No value to stand behind, so the field stays empty.", ""]]
    .forEach(([a, c, p, s], i) => div("abs st", `<i style="background:${COL[c]}"></i><b style="color:${COL[c]}">${a}</b><p>${p}</p><small>${s}</small>`, `left:${208 + i * 517}px`, $("states")));
  // results
  const host = $("results"), sheet = div("abs", "", "left:210px;top:96px;width:1500px;height:832px;overflow:hidden;border-radius:10px", host); sheet.id = "sheet";
  div("abs", "", "left:0;top:0;width:1500px;height:499px;background:url(/demo/assets/sheet.jpg) 0 0/1500px auto", sheet).id = "mosaic";
  const g = svg("svg", { viewBox: "0 0 1500 499", width: 1500, height: 499 }); g.id = "marks"; g.style.cssText = "position:absolute;left:0;top:0"; sheet.append(g);
  div("abs", "", "left:0;top:700px;font-size:36px;color:#cfd3cd", sheet).id = "mcap";
  const b = [["One reading from Patram", R.patram_one_read], ["Accept when two Patram readings agree", R.patram_two_reads_agree], ["Satyapan’s rules", R.satyapan]], max = R.patram_one_read.n, n = (x) => x.toLocaleString("en-US");
  b.forEach(([name, v], i) => { const w = v.n / max * 1040, e = div("abs bar", `<h4>${name}</h4><div class="t" style="width:${w}px;${i === 2 ? "background:var(--ok)" : ""}"><u style="width:${v.unsafe / v.n * 100}%"></u></div><p style="left:${w + 22}px">${n(v.n)} accepted<span style="margin-left:22px;color:${v.unsafe ? COL.bad : COL.ok}">${v.unsafe ? n(v.unsafe) + " wrong" : "none wrong"}</span></p>`, `top:${206 + i * 168}px`, host); e.id = "bar" + i; });
  div("abs k", "Values that would be accepted without a person. Wrong means misread, or a value that needed a person.", "left:210px;top:128px;color:#c9cdc8;font-size:26px", host).id = "bk";
  const f = R.fields, pc = (k) => Math.round(R.status[k] / f * 100) + "%";
  const st = div("abs mono", [["ACCEPT", "ok", "could be accepted"], ["SEND_FOR_REVIEW", "warn", "sent for review"], ["ABSTAIN", "bad", "abstained"]].map(([k, c, s]) => `<span style="margin-right:64px"><b style="color:${COL[c]};font-size:52px;font-weight:660;letter-spacing:-.03em">${pc(k)}</b> <span style="font-size:27px;color:#c9cdc8">${s}</span></span>`).join("") + `<div style="font-size:22px;color:var(--dim);margin-top:4px">Of all ${n(f)} fields, with Satyapan’s rules</div>`, "left:210px;top:760px", host); st.id = "stat";
  div("abs big", "The rules were chosen on this data.<br><span style='color:#8d968f'>These numbers are not proof.</span>", "top:190px;font-size:78px", host).id = "np";
  window.STATUS.forEach(([a, s, c], i) => { div("abs next mono", `<b>${a}</b><span>${s}</span><small>${c}</small>`, `left:${208 + i * 517}px;top:520px`, host).id = "nx" + i; });
}

async function seek(t) {
  const S = SC, show = (id, a, b, fi = .4, fo = .35) => { const o = P(t, a, fi) * (1 - P(t, b - fo, fo)); $(id).style.opacity = o; $(id).style.visibility = o > 0 ? "visible" : "hidden"; return o > 0; };
  // chip
  let chip = null; for (const c of CHIPS()) if (t >= c[0] && t < c[1] + .25) chip = c;
  if (chip) { const o = P(t, chip[0], .4) * (1 - P(t, chip[1], .25)); $("chip").style.opacity = o; $("chip").lastElementChild.textContent = chip[2].toUpperCase(); $("chip").firstElementChild.style.cssText = `background:${COL[chip[3]]};width:${26 * P(t, chip[0], .6)}px`; } else $("chip").style.opacity = 0;
  // subtitles
  const s = TL.subs.find((c) => t >= c.start - .02 && t < c.end); $("sub").replaceChildren(...(s ? s.lines.map((x) => { const e = document.createElement("div"); e.textContent = x; return e; }) : []));

  // 1. hook
  if (show("hook", -.5, S.s1.end + .1, .4, .5)) {
    const e = P(t, .9, 3.6, io), z = mix(.86 + .02 * t / 5, 6.2, e) + Math.max(0, t - 4.5) * .035, cx = mix(635, 300, e), cy = mix(414, 657, e), py = mix(500, 330, P(t, 6.8, 1.3, io));
    $("doc").style.transform = `translate(${960 - cx * z}px,${py - cy * z}px) scale(${z})`; $("hook").style.filter = `brightness(${mix(.35, 1, P(t, -.2, .9))})`;
    const r = P(t, word("s1_2", "blurred") - .1, 1.6, io) * 900; $("blur").style.clipPath = `circle(${r}px at 320px 657px)`;
    const h = $("docsvg"); h.replaceChildren(); const a = word("s1_2", "blurred") + .1, o = P(t, a, .4); if (o) h.append(svg("path", { d: `M314 669 h${12 * P(t, a, .5)}`, stroke: "#d9871a", "stroke-width": 1.6, opacity: o }));
    const v0 = P(t, .9, 1.6, io), veil = P(t, 7, 1), base = mix(100, 82, v0); $("hook").style.setProperty("--a", `${mix(base, 42, veil)}%`); $("hook").style.setProperty("--b", `${mix(mix(100.1, 88, v0), 56, veil)}%`); set($("hk"), P(t, 7.5, .8), (1 - P(t, 7.5, 1)) * 40);
  }
  // 2. brand
  const b0 = S.s2.start; if (show("brand", b0 - .1, b0 + 5.1, .3, .5)) { const k = P(t, b0, 1.4), x = P(t, b0 + 4.3, .9, io); set($("bm"), k, 34 * (1 - k) - 40 * x, 1.05 - .05 * k); set($("bd"), P(t, b0 + .35, .9), -40 * x); set($("bl"), P(t, b0 + .8, .9), 20 * (1 - P(t, b0 + .8, .9)) - 40 * x); }
  // the app, in four stretches
  const D = L.s5_5.start - .35, app = [["dashboard", b0 + 4.5, S.s3.start], ["extraction", S.s3.start, S.s4.start], ["validation", S.s4.start, S.s5.start], ["difficult_case", S.s5.start, D], ["evidence", L.s6_2.start - .5, S.s7.start]];
  const cur = app.find(([, a, b]) => t >= a && t < b); $("app").style.visibility = cur ? "visible" : "hidden";
  if (cur) {
    const [name, a, b] = cur, first = name === "dashboard", o = P(t, a, first ? .7 : name === "evidence" ? .5 : .001) * (["difficult_case", "evidence"].includes(name) ? 1 - P(t, b - .35, .35) : 1);
    $("app").style.opacity = o; await shot(name, t);
    const k = first ? P(t, a, 1.5) : 1; $("frame").style.transform = `translateY(${90 * (1 - k)}px) scale(${.9 + .1 * k})`;
    const h = $("over"), C = CL[name].rects; h.replaceChildren(); const full = [0, 0, 1600];
    if (first) camera([[0, 0, ...full], [L.s2_2.start + 6.0, 1.4, 640, 130, 960]], t);
    if (name === "extraction") {
      camera([[0, 0, ...full], [L.s3_2.start + .2, 1.3, 880, 40, 720], [L.s3_3.start + .2, 1.4, ...full], [word("s3_3", "line") - .9, 1.5, 252, 262, 1134 + 214], [L.s3_4.start + .1, 1.3, 560, 100, 1040]], t);
      const [x, y, w] = C.taxable, z = L.s3_4.start + 1.9; box(h, t, z, 99999, [954, 640, 116, 16], "ok", 4); wire(h, t, z + .2, 99999, 1078, 648, x + 2, y + 44, "ok"); box(h, t, z + 1, 99999, [x + 6, y + 33, 126, 17], "ok", 3);
      const sp = L.s3_2.start + 1.95; box(h, t, sp, sp + 1.05, [1142, C.gstinReads[1], 436, 36], "ok", 3); box(h, t, sp + 1.1, L.s3_3.start - .1, [1142, C.gstinReads[1] + 36, 436, 36], "ok", 3);
      const q = word("s3_3", "line") + .3; box(h, t, q, L.s3_4.start, [286, 435, 788, 199], "ok", 3); box(h, t, q + .3, L.s3_4.start, C.items, "ok", 4);
    }
    if (name === "validation") {
      const tx = word("s4_1", "tax"), to = word("s4_1", "total"), f2 = word("s4_3", "figures"), w2 = word("s4_3", "words");
      camera([[0, 0, 560, 100, 1040], [a + .1, 1.2, 256, 40, 1344], [L.s4_2.start - .2, 1.2, 880, 90, 720], [L.s4_3.start - .5, 1.3, 270, 440, 818], [L.s4_4.start + .1, 1.4, 880, 110, 720]], t);
      const g = C.gstin, x = C.tax, g0 = word("s4_1", "GSTIN") - .5, g1 = tx - 1.4; box(h, t, g0, g1, [404, 210, 156, 16], "ok", 4); wire(h, t, g0 + .1, g1, 566, 219, g[0] + 2, g[1] + 44, "ok"); box(h, t, g0 + .8, g1, C.gstinChecks, "ok");
      box(h, t, tx + .5, to - .5, [976, 664, 94, 78], "ok", 4); wire(h, t, tx + .65, to - .5, 1078, 700, x[0] + 2, x[1] + 44, "ok"); box(h, t, tx + 1.1, to - .5, [C.taxChecks[0], C.taxChecks[1], 330, 24], "ok");
      box(h, t, L.s4_2.start + .5, L.s4_3.start - .3, C.reads, "ok"); box(h, t, word("s4_2", "arithmetic"), L.s4_3.start - .3, [C.checks[0], C.checks[1] + 50, 262, 22], "ok");
      box(h, t, f2, L.s4_4.start + .4, [936, 779, 136, 25], "warn", 5); box(h, t, w2, L.s4_4.start + .4, [290, 829, 456, 13], "warn", 5); wire(h, t, w2 + .3, L.s4_4.start + .4, 1004, 812, 756, 834, "warn", 1004);
      box(h, t, word("s4_4", "keeps") - .2, 99999, C.bad, "bad");
    }
    if (name === "difficult_case") {
      const w3 = word("s5_4", "words"), y = [226, 0];
      camera([[0, 0, ...full], [L.s5_1.start + 1.0, 1.6, 252, 96, 860], [L.s5_2.start - .5, 1.2, 880, 124, 720], [w3 - .7, 1.0, 262, 318, 640]], t);
      box(h, t, L.s5_2.start + .7, word("s5_3", "alone") - .5, C.r1, "warn", 3); box(h, t, word("s5_3", "alone") - .4, word("s5_3", "enlarged") - .5, C.r2, "warn", 3); box(h, t, word("s5_3", "enlarged") - .4, L.s5_4.start - .1, C.r3, "warn", 3);
      box(h, t, word("s5_4", "arithmetic") - .2, 99999, C.b1, "bad", 3); box(h, t, w3 - .2, 99999, [293, 549, 376, 13], "warn", 3);
    }
    if (name === "evidence") {
      const u = CL[name], z = L.s6_3.start; camera([[0, 0, ...full], [a + .5, 1.5, 860, 50, 740], [z + .1, 1.3, 700, 60, 900], [z + 4.6, 1.2, 888, 499, 712]], t);
      box(h, t, word("s6_2", "says") - .3, z - .1, C.reads, "warn", 4); box(h, t, word("s6_2", "leaves"), z - .1, [C.place[0] + 6, C.place[1] + 8, 200, 48], "bad", 4);
    }
  }
  // 5b. the digit
  if (show("digits", D, L.s6_1.start - .5, .4, .4)) { [...$("rows").children].forEach((e, i) => { const a = i === 4 ? D + 1.0 : i === 3 ? D + 1.15 : D + .12 + i * .2; set(e, P(t, a, .6), 26 * (1 - P(t, a, .7))); }); }
  // 6a. three outcomes
  if (show("states", L.s6_1.start - .5, L.s6_2.start - .25)) [["accepted"], ["sent"], ["left"]].forEach(([w], i) => { const e = $("states").children[i], a = word("s6_1", w) - .15, k = P(t, a, .7); const b = P(t, L.s6_1.start - .3 + i * .15, .7); set(e, mix(.22 * b, 1, k), 24 * (1 - b)); e.firstElementChild.style.transform = `scaleX(${P(t, a, 1, io)})`; });
  // 7. results
  if (show("results", S.s7.start, S.s8.start)) {
    const a2 = L.s7_2.start, a3 = L.s7_3.start, m = $("sheet"), o1 = 1 - P(t, a2 - .45, .4); m.style.opacity = o1; m.style.visibility = o1 ? "visible" : "hidden";
    if (o1) {
      const z = mix(2.4, 1, P(t, S.s7.start - .2, 3, io)); for (const e of [$("mosaic"), $("marks")]) { e.style.transformOrigin = "0 0"; e.style.transform = `translate(${mix(-1000, 0, (2.4 - z) / 1.4)}px,${mix(-120, 150, (2.4 - z) / 1.4)}px) scale(${z})`; }
      const hits = [["blur", "blurred or low resolution", (k) => /blur|low_res/.test(k[1])], ["missing", "with a field missing from the page", (k) => k[0] === "missing_field"], ["conflicting", "with totals that contradict each other", (k) => /words_mismatch|arithmetic/.test(k[0])], ["wrong", "not a tax invoice at all", (k) => k[0] === "wrong_doc"]].map(([w, n, f]) => [word("s7_1", w) - (w === "blur" ? .75 : .1), f, n]);
      $("mcap").style.opacity = 0; let on = -1; hits.forEach(([a], i) => { if (t >= a) on = i; }); const g = $("marks"); g.replaceChildren();
      if (on >= 0) { const [a, f, nm] = hits[on], c = $("mcap"); c.innerHTML = `<b>${KIND.filter(f).length}</b> ${nm}`; c.style.opacity = P(t, a, .25); KIND.forEach((k, n) => { const x = n % 25 * 60, y = Math.floor(n / 25) * 41.6; f(k) ? g.append(svg("rect", { x: x + 1.2, y: y + 1.2, width: 57.6, height: 39.2, rx: 2, stroke: COL.warn, "stroke-width": 2.4, fill: "none", opacity: P(t, a, .25) })) : g.append(svg("rect", { x, y, width: 60, height: 41.6, fill: "#0b0d0c", opacity: on ? .68 : .68 * P(t, a, .3) })); }); }
    }
    const o2 = P(t, a2 - .1, .5) * (1 - P(t, a3 - .4, .4)), cues = [a2 + .35, word("s7_2", "one") + 2.6, word("s7_2", "Satyapan") - .3];
    $("bk").style.opacity = o2; cues.forEach((a, i) => { const e = $("bar" + i); set(e, o2 * P(t, a, .5), 20 * (1 - P(t, a, .6))); const k = P(t, a, 1.1, io); e.children[1].style.clipPath = `inset(0 ${100 - 100 * k}% 0 0 round 6px)`; e.children[1].firstElementChild.style.opacity = P(t, a + 1, .5); e.children[2].style.opacity = P(t, a + .8, .5); });
    set($("stat"), o2 * P(t, cues[2] + 2.2, .7), 18 * (1 - P(t, cues[2] + 2.2, .8)));
    set($("np"), P(t, a3, .7), 24 * (1 - P(t, a3, .8))); [0, 1, 2].forEach((i) => { const a = word("s7_3", "unseen") - .2 + i * .45; set($("nx" + i), P(t, a, .6), 22 * (1 - P(t, a, .7))); });
  }
  // 8. end
  const z = S.s8.start; if (show("end", z, S.s8.end + .02, .5, .75)) { [["e1", L.s8_1.start - .5], ["e2", L.s8_1.start + .35], ["e3", L.s8_1.start + 1.5], ["e4", L.s8_2.start + 1.6], ["e5", L.s8_2.start + 2.1]].forEach(([i, a]) => set($(i), P(t, a, .9), 22 * (1 - P(t, a, 1)))); }
}
window.ready = (async () => {
  const j = async (u) => (await fetch(u)).json(); TL = await j("timeline.json"); R = await j("results.json"); KIND = await j("/demo/assets/sheet.json"); window.STATUS = await j("status.json");
  for (const c of ["dashboard", "extraction", "validation", "difficult_case", "evidence"]) CL[c] = await j(`/clips/${c}/clip.json`);
  L = Object.fromEntries(TL.lines.map((l) => [l.id, l])); SC = Object.fromEntries(TL.scenes.map((s) => [s.id, s])); build();
  await Promise.all(["500 30px Inter", "650 30px Inter", "660 30px Anek"].map((f) => document.fonts.load(f, "Aa₹"))); await document.fonts.load("500 30px Anek", "सत्यापन"); await document.fonts.ready; await Promise.all([...document.images].filter((i) => i.src).map((i) => i.decode())); return TL.total;
})();
window.seek = seek;
