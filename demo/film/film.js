"use strict";
const $ = (i) => document.getElementById(i), NS = "http://www.w3.org/2000/svg";
const clamp = (x) => Math.max(0, Math.min(1, x)), mix = (a, b, e) => a + (b - a) * e;
const io = (x) => x < .5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2, out = (x) => 1 - (1 - x) ** 4;
const P = (t, a, d, f = out) => f(clamp((t - a) / d));                      // 0 to 1 from time a, lasting d
const set = (e, o, y = 0, s = 1) => { e.style.opacity = o; e.style.transform = `translateY(${y}px) scale(${s})`; };
const div = (cls, html, css = "", at) => { const d = document.createElement("div"); d.className = cls; d.innerHTML = html; d.style.cssText = css; at.append(d); return d; };
let TL, R, ASKED, CL = {}, L, W, SC;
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
const n = (x) => (+x).toLocaleString("en-US"), rupees = (x) => "₹" + Math.round(+x).toLocaleString("en-IN");
const CHIPS = () => [
  [SC.s3.start + .3, L.s3_2.start - .2, "The running app · synthetic invoices, stored Patram answers", "ok"], [L.s3_2.start, L.s3_3.start - .2, "Accepted: every check passed", "ok"], [L.s3_3.start, SC.s3.end - .2, "Three answers agree, all three wrong", "bad"],
  [SC.s4.start + .3, SC.s4.end - .2, "Read correctly, but the page contradicts itself", "warn"], [SC.s5.start + .4, SC.s5.end - .3, "Asking Patram to check itself", "warn"],
  [SC.s6.start + .4, L.s6_2.start - .2, "Difficult documents", "warn"], [L.s6_2.start, L.s6_3.start - .4, "Two answers agree, both wrong", "bad"],
  [SC.s7.start + .4, L.s7_2.start - .2, "An instruction hidden in the page", "warn"], [L.s7_2.start, SC.s7.end - .3, "Reported, never followed", "ok"],
  [SC.s8.start + .3, L.s8_2.start - .4, "Certification · scored once", "ok"], [L.s8_2.start - .1, L.s8_4.start - .4, "400 new invoices · the five fields it may accept", "ok"], [L.s8_4.start - .1, SC.s8.end - .3, "Two attempts, both reported", "warn"],
  [SC.s9.start + .3, SC.s9.end - .3, "Harder tests · scored once, same frozen rules", "warn"]];

function build() {
  const rows = [["Whole invoice", "27,54", "0", "bad"], ["Field alone", "27,54", "4", "bad"], ["Enlarged", "27,54", "4", "bad"], ["Printed on the page", "27,54", "1", "ok"]];
  rows.forEach(([a, b, d, c], i) => div("abs rd mono", `<span>${a}</span><b>₹${b}<em style="color:${COL[c]}">${d}</em></b>`, `top:${206 + i * 140 + (i === 3 ? 44 : 0)}px`, $("rows")));
  div("abs", "", "left:480px;width:960px;height:2px;top:650px;background:#39413c", $("rows"));
  [["Accept", "ok", "At least two readings agree, and every check that applies passes."], ["Send to a person", "warn", "Something disagrees. The person gets the value and the evidence."], ["Leave empty", "bad", "No value to stand behind, so there is no guess."]]
    .forEach(([a, c, p], i) => div("abs st", `<i style="background:${COL[c]}"></i><b style="color:${COL[c]}">${a}</b><p>${p}</p>`, `left:${208 + i * 517}px`, $("states")));
  // Patram asked to check itself
  const A = $("asked"); div("abs", "“Do the words match the figures?”", "left:260px;top:128px;font-size:46px;font-weight:640;letter-spacing:-.025em", A).id = "aq";
  div("abs ar ah", ["Total in figures", "Total in words", "Patram said", "In fact"].map((x) => `<span>${x}</span>`).join(""), "top:216px", A).id = "ah";
  ASKED.forEach((r, i) => { const ok = +r.figures === +r.words; div("abs ar mono", `<span>${rupees(r.figures)}</span><span class="w">${rupees(r.words)}</span><span class="y">${r.said}</span><span class="f" style="color:${COL[ok ? "ok" : "bad"]}">${ok ? "They match" : "They differ"}</span>`, `top:${268 + i * 72}px`, A).id = "ar" + i; });
  div("abs", "8 development invoices. The amounts in words are shown here as numbers.", "left:260px;top:862px;font-size:23px;color:var(--dim)", A).id = "an";
  // results
  const host = $("results"), sheet = div("abs", "", "left:210px;top:96px;width:1500px;height:832px;overflow:hidden;border-radius:10px", host); sheet.id = "sheet";
  div("abs", "", "left:0;top:0;width:1500px;height:666px;background:url(/demo/assets/sheet400.jpg) 0 0/1500px auto", sheet).id = "mosaic";
  div("abs", "<b>400</b> new synthetic invoices, read by Patram after the rules were frozen", "left:0;top:716px;font-size:36px;color:#cfd3cd", sheet).id = "mcap";
  const s2 = R.second, b = [["Trust one Patram answer", s2.one_read], ["Accept when two answers agree", s2.two_reads], ["Satyapan", s2.satyapan]], max = s2.one_read.n;
  b.forEach(([name, v], i) => { const w = v.n / max * 1010, e = div("abs bar", `<h4>${name}</h4><div class="t" style="width:${w}px;${i === 2 ? "background:var(--ok)" : ""}"><u style="width:${v.unsafe / v.n * 100}%"></u></div><p style="left:${w + 22}px">${n(v.n)} accepted<span style="margin-left:22px;color:${v.unsafe ? COL.bad : COL.ok}">${v.unsafe ? n(v.unsafe) + " unsafe" : "0 unsafe"}</span></p>`, `top:${206 + i * 168}px`, host); e.id = "bar" + i; });
  div("abs", `${n(s2.satyapan.of)} values. Unsafe means misread, or a value that needed a person.`, "left:210px;top:128px;color:#c9cdc8;font-size:26px", host).id = "bk";
  const big = (v, c, s) => `<span style="margin-right:84px"><b style="color:${COL[c]};font-size:52px;font-weight:660;letter-spacing:-.03em">${v}</b><span style="font-size:27px;color:#c9cdc8;margin-left:16px">${s}</span></span>`, F = R.all_fields;
  div("abs mono", big(n(s2.satyapan.of - s2.satyapan.n), "warn", "sent to a person") + `<div style="font-size:23px;color:var(--dim);margin-top:4px">Three more fields always go to a person. Counting all eight, ${Math.round(F.n / F.of * 100)}% were accepted.</div>`, "left:210px;top:752px", host).id = "stat";
  const card = (id, x, v, c, a, d, e) => div("abs next mono", `<b style="color:${COL[c]}">${v}</b><span>${a}</span><small>${d}</small>${e ? `<p>${e}</p>` : ""}`, `left:${x}px`, host).id = id;
  card("t0", 300, R.first.satyapan.unsafe, "bad", "unsafe values", "First attempt: not passed", `${n(R.first.satyapan.n)} accepted on ${R.first.documents} invoices. We made the rules stricter.`);
  card("t1", 1020, s2.satyapan.unsafe, "ok", "unsafe values", "Second attempt: passed", `At most ${(s2.upper95 * 100).toFixed(2)}% of invoices like these contain one, with 95% confidence. The limit was 1%.`);
  [["stress", "ok", "difficult documents"], ["layouts", "warn", "invoices in unseen layouts"], ["receipts", "bad", "real shop receipts"]].forEach(([k, c, name], i) => { const v = R[k]; card("h" + i, 208 + i * 517, v.satyapan.unsafe, c, `unsafe of ${n(v.satyapan.n)} accepted`, `${v.documents} ${name}`, `One Patram answer:<br>${v.one_read.unsafe} unsafe of ${n(v.one_read.n)} accepted`); });
}

async function seek(t) {
  const S = SC, show = (id, a, b, fi = .4, fo = .35) => { const o = P(t, a, fi) * (1 - P(t, b - fo, fo)); $(id).style.opacity = o; $(id).style.visibility = o > 0 ? "visible" : "hidden"; return o > 0; };
  let chip = null; for (const c of CHIPS()) if (t >= c[0] && t < c[1] + .25) chip = c;
  if (chip) { const o = P(t, chip[0], .4) * (1 - P(t, chip[1], .25)); $("chip").style.opacity = o; $("chip").lastElementChild.textContent = chip[2].toUpperCase(); $("chip").firstElementChild.style.cssText = `background:${COL[chip[3]]};width:${26 * P(t, chip[0], .6)}px`; } else $("chip").style.opacity = 0;
  const s = TL.subs.find((c) => t >= c.start - .02 && t < c.end); $("sub").replaceChildren(...(s ? s.lines.map((x) => { const e = document.createElement("div"); e.textContent = x; return e; }) : []));

  // 1. hook
  if (show("hook", -.5, S.s1.end + .1, .4, .4)) {
    const q = word("s1_1", "blurred"), e = P(t, .5, 2.9, io), z = mix(.86 + .02 * t / 5, 6.2, e) + Math.max(0, t - 3.4) * .035, cx = mix(635, 300, e), cy = mix(414, 657, e), py = mix(500, 330, P(t, 4.3, 1, io));
    $("doc").style.transform = `translate(${960 - cx * z}px,${py - cy * z}px) scale(${z})`; $("hook").style.filter = `brightness(${mix(.35, 1, P(t, -.2, .9))})`;
    $("blur").style.clipPath = `circle(${P(t, q - .2, 1.2, io) * 900}px at 320px 657px)`;
    const h = $("docsvg"); h.replaceChildren(); const o = P(t, q + .1, .4); if (o) h.append(svg("path", { d: `M314 669 h${12 * P(t, q + .1, .5)}`, stroke: "#d9871a", "stroke-width": 1.6, opacity: o }));
    const v0 = P(t, .5, 1.6, io), veil = P(t, 4.3, .8), base = mix(100, 82, v0); $("hook").style.setProperty("--a", `${mix(base, 42, veil)}%`); $("hook").style.setProperty("--b", `${mix(mix(100.1, 88, v0), 56, veil)}%`); set($("hk"), P(t, 4.5, .6), (1 - P(t, 4.5, .8)) * 40);
  }
  // 2. brand, then who does what, then the three outcomes
  const b0 = S.s2.start, f0 = word("s2_1", "BharatGen") - .5, st0 = L.s2_2.start - .45;
  if (show("brand", b0 - .1, f0 + .1, .3, .4)) { const k = P(t, b0, 1.4); set($("bm"), k, 34 * (1 - k), 1.05 - .05 * k); set($("bd"), P(t, b0 + .35, .9)); set($("bl"), P(t, b0 + .8, .9), 20 * (1 - P(t, b0 + .8, .9))); }
  if (show("flow", f0, st0 + .1, .4, .4)) {
    const a = word("s2_1", "Patram") - .2, c = word("s2_1", "Satyapan", 1) - .2, k = P(t, a + .3, 3.2, io); set($("fp"), P(t, f0, .7), 30 * (1 - P(t, f0, .9)));
    $("fs").style.cssText += `;top:${k * 100}%;opacity:${k > 0 && k < 1 ? 1 : 0}`; set($("f1"), P(t, a, .6), 24 * (1 - P(t, a, .8))); set($("f2"), P(t, c, .6), 24 * (1 - P(t, c, .8)));
  }
  if (show("states", st0, S.s3.start + .05)) ["accepted", "sent", "left"].forEach((w, i) => { const e = $("states").children[i], a = word("s2_2", w) - .15, k = P(t, a, .6), b = P(t, st0 + i * .12, .6); set(e, mix(.22 * b, 1, k), 24 * (1 - b)); e.firstElementChild.style.transform = `scaleX(${P(t, a, .9, io)})`; });
  // the app
  const D = L.s6_3.start - .45, app = [["desk", S.s3.start, S.s4.start], ["conflict", S.s4.start, S.s5.start], ["difficult_case", S.s6.start, D], ["planted", S.s7.start, S.s8.start]];
  const cur = app.find(([, a, b]) => t >= a && t < b); $("app").style.visibility = cur ? "visible" : "hidden";
  if (cur) {
    const [name, a, b] = cur, first = name === "desk"; $("app").style.opacity = P(t, a, first ? .7 : .35) * (1 - P(t, b - .3, .3)); await shot(name, t);
    const k = first ? P(t, a, 1.4) : 1; $("frame").style.transform = `translateY(${70 * (1 - k)}px) scale(${.92 + .08 * k})`;
    const h = $("over"), C = CL[name].rects; h.replaceChildren(); const full = [0, 0, 1600];
    if (first) {
      const ag = word("s3_1", "again"), gs = word("s3_1", "GSTIN"), a2 = L.s3_2.start, a3 = L.s3_3.start, hw = word("s3_3", "handwritten"), cd = word("s3_3", "check");
      camera([[0, 0, ...full], [ag - .6, 1.2, 880, 170, 720], [a2 - .9, 1.0, 880, 495, 720], [a3 - .2, 1.2, 880, 90, 720], [hw - .7, 1.1, 262, 250, 520], [cd - .9, 1.0, 880, 110, 720]], t);
      box(h, t, ag + .4, gs - .3, C.supplierReads, "ok", 4); box(h, t, gs - .1, a2 - 1.1, [1142, 468, 170, 52], "ok", 3);
      box(h, t, word("s3_2", "four"), a3 - .5, [C.done[0] - 8, C.done[1] + 2, C.done[2] + 14, C.done[3]], "ok", 0);
      box(h, t, word("s3_3", "answers"), hw - .4, C.reads, "bad", 4); box(h, t, hw + .2, cd - .7, [296, 351, 198, 18], "bad", 4, 1.8); box(h, t, cd, 99999, C.bad, "bad", 4);
    }
    if (name === "conflict") {
      const f = word("s4_1", "figures"), w = word("s4_1", "words"), z = L.s4_2.start; camera([[0, 0, 640, 100, 960], [a + .2, 1.1, 880, 130, 720], [f - .8, 1.1, 270, 440, 818], [z - .1, 1.1, 880, 130, 720]], t);
      box(h, t, word("s4_1", "every"), f - .7, C.reads, "ok", 4); box(h, t, f, z, [936, 779, 136, 25], "warn", 5); box(h, t, w, z, [290, 829, 456, 13], "warn", 5); wire(h, t, w + .3, z, 1004, 812, 756, 834, "warn", 1004); box(h, t, z + .9, 99999, C.bad, "bad", 4);
    }
    if (name === "difficult_case") {
      const r = word("s6_1", "Patram"), g = word("s6_2", "answers"), x = word("s6_2", "arithmetic"), w = word("s6_2", "words"), tw = word("s6_2", "twice");
      camera([[0, 0, ...full], [word("s6_1", "badly") - .3, 1.3, 252, 96, 860], [r - .4, 1.1, 880, 190, 720], [w - .8, .9, 262, 318, 640]], t);
      box(h, t, r + .6, L.s6_2.start - .1, C.r1, "warn", 3); box(h, t, tw, g - .1, C.r2, "warn", 3); box(h, t, tw + .5, g - .1, C.r3, "warn", 3); box(h, t, g, x - .1, [C.r2[0], C.r2[1], C.r2[2], C.r2[3] * 2], "bad", 3);
      box(h, t, x, w - .7, C.b1, "bad", 3); box(h, t, w, 99999, [293, 549, 376, 13], "warn", 3);
    }
    if (name === "planted") {
      const z = L.s7_2.start, o = word("s7_2", "treats"); camera([[0, 0, ...full], [word("s7_1", "faint") - .7, 1.3, 270, 560, 500], [z - .5, 1.1, 880, 60, 720], [o - .5, 1, 880, 400, 720]], t);
      box(h, t, word("s7_1", "instruction") - .1, z - .4, [290, 684, 437, 12], "warn", 4, 1.8); box(h, t, word("s7_2", "reports"), o - .4, [C.alert[0] - 38, C.alert[1] - 10, 436, C.alert[3] + 20], "warn", 3); box(h, t, o + .5, 99999, [1142, 508, 128, 24], "ok", 5);
    }
  }
  if (show("digits", D, S.s7.start + .05, .35, .35)) [...$("rows").children].forEach((e, i) => { const a = i === 4 ? D + .8 : i === 3 ? D + .9 : D + .1 + i * .15; set(e, P(t, a, .5), 26 * (1 - P(t, a, .6))); });
  // 5. Patram asked to check itself
  if (show("asked", S.s5.start, S.s6.start + .05)) {
    const q = word("s5_1", "asked") - .3, r = word("s5_1", "whether") - .2, y = word("s5_1", "yes") - .1, d = L.s5_2.start; set($("aq"), P(t, S.s5.start + .2, .7), 20 * (1 - P(t, S.s5.start + .2, .8))); set($("ah"), P(t, q, .6)); set($("an"), P(t, q, .6));
    ASKED.forEach((x, i) => { const e = $("ar" + i), same = +x.figures === +x.words, k = P(t, d + .2, .6); set(e, P(t, q + i * .1, .5) * (same ? 1 - .55 * k : 1), 16 * (1 - P(t, q + i * .1, .6))); e.querySelector(".y").style.opacity = P(t, y + i * .07, .3); e.querySelector(".f").style.opacity = P(t, d + .1 + i * .06, .4); });
  }
  // 8 and 9. results
  if (show("results", S.s8.start, S.s10.start + .05)) {
    const a2 = L.s8_2.start, a4 = L.s8_4.start, a9 = S.s9.start, m = $("sheet"), o1 = 1 - P(t, a2 - .5, .4); m.style.opacity = o1; m.style.visibility = o1 ? "visible" : "hidden";
    if (o1) { const z = mix(2.4, 1, P(t, S.s8.start - .2, 4, io)), e = $("mosaic"), k = (2.4 - z) / 1.4; e.style.transformOrigin = "0 0"; e.style.transform = `translate(${mix(-1000, 0, k)}px,${mix(-300, 20, k)}px) scale(${z})`; const c = word("s8_1", "Patram") - .2; set($("mcap"), P(t, c, .5), 14 * (1 - P(t, c, .6))); }
    const o2 = P(t, a2 - .15, .4) * (1 - P(t, a4 - .4, .35)), cues = [a2 + .1, word("s8_2", "Wait") - .1, L.s8_3.start]; $("bk").style.opacity = o2;
    cues.forEach((a, i) => { const e = $("bar" + i); set(e, o2 * P(t, a, .5), 20 * (1 - P(t, a, .6))); const k = P(t, a, 1.1, io); e.children[1].style.clipPath = `inset(0 ${100 - 100 * k}% 0 0 round 6px)`; e.children[1].firstElementChild.style.opacity = P(t, a + 1, .5); e.children[2].style.opacity = P(t, a + .8, .5); });
    const o = word("s8_3", "other") - .2; set($("stat"), o2 * P(t, o, .6), 18 * (1 - P(t, o, .7)));
    const cards = [["t0", word("s8_4", "first") - .3, a9], ["t1", a4 - .1, a9], ["h0", L.s9_1.start, S.s10.start], ["h1", L.s9_2.start, S.s10.start], ["h2", L.s9_3.start, S.s10.start]]; cards.forEach(([i, a, z]) => set($(i), P(t, a, .6) * (1 - P(t, z - .35, .3)), 22 * (1 - P(t, a, .7))));
  }
  // 10. end
  const z = S.s10.start; if (show("end", z, S.s10.end + .02, .5, .7)) [["e1", L.s10_1.start - .3], ["e2", word("s10_1", "Satyapan") - .2], ["e3", word("s10_1", "knows") - .1], ["e4", L.s10_1.end + .1], ["e5", L.s10_1.end + .5]].forEach(([i, a]) => set($(i), P(t, a, .8), 22 * (1 - P(t, a, .9))));
}
window.ready = (async () => {
  const j = async (u) => (await fetch(u)).json(); TL = await j("timeline.json"); R = await j("results.json"); ASKED = await j("asked.json");
  for (const c of ["desk", "conflict", "difficult_case", "planted"]) CL[c] = await j(`/clips/${c}/clip.json`);
  L = Object.fromEntries(TL.lines.map((l) => [l.id, l])); SC = Object.fromEntries(TL.scenes.map((s) => [s.id, s])); build();
  await Promise.all(["500 30px Inter", "650 30px Inter", "660 30px Anek"].map((f) => document.fonts.load(f, "Aa₹"))); await document.fonts.load("500 30px Anek", "सत्यापन"); await document.fonts.ready;
  await Promise.all([...document.images].filter((i) => i.src).map((i) => i.decode())); const wall = new Image(); wall.src = "/demo/assets/sheet400.jpg"; await wall.decode(); return TL.total;
})();
window.seek = seek;
